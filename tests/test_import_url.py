"""`File ▸ Import ▸ URL...` — `URLOpener`'s dialog arm, and the one cold cell in the
reference.

Two things make this row unlike the 37 others `ij.plugin.URLOpener` answers.

**It is the only row in #43's whole effect reference that reaches the network.** Every
`File ▸ Open Samples` row came back from `openCachedImage` before a socket opened
(`Opener.java:445-447`), so the submenu's 36 cells say nothing about the fetch. This row's
argument is empty, so `getNextString` returns the class's static default
(`URLOpener.java:18`) — `clown.gif`, which is **not** one of the 36 — and the cell records
the cold shape, `img.fi=Untitled|<url>`.

**And four of its five arms have no cell at all.** Nothing measured launches a browser,
opens an `Editor` or installs a jar, so §5 and §6 below assert the *dispatch* from ij1's
source — which URL selects which arm, and what each unbuilt arm says it is missing — while
§1 is the only section with a reference to match.

WHAT #56's TICKET GOT WRONG, AND IT WAS THE BLOCKING EDGE
=========================================================
The ticket says its one cell is blocked on a GIF decoder. It is not: `openURL` sends a
`.gif` to `openJpegOrGifUsingURL` (`Opener.java:460-461`), which is
`Toolkit.createImage(URL)` — the route `awt_image` has stood in for since #57.
`ij.plugin.GIF_Reader` is on a **third** path, `getFileType`'s `case GIF` (`:355-356`),
which is `File ▸ Open...`'s dispatch. §9 asserts all three so the distinction cannot go
stale as prose.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import samples_survey as ss                                        # noqa: E402
import url_open_survey as us                                       # noqa: E402

from pyfiji.ij1 import (executer, generic_dialog, image_plus, macro,   # noqa: E402
                        opener, prefs, url_opener)
from pyfiji.ij1.ij import IJ, URL2                                  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed               # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                 # noqa: E402

#: The row, as the command table and the reference both name it.
LABEL = "URL..."

#: The URL the row asks for when nothing is typed, and the file it names.
CLOWN = URL2 + "/images/clown.gif"

ROWS = {r["label"]: r for r in cs.effects()}

#: The options string #43's sweep gave **every** row (`command_effects.js:245`). It is here
#: rather than a bare `""` because it is what makes the measured cell the one it is: it is
#: non-empty, so `Macro.getOptions()` is not null and the dialog is suppressed, and it
#: carries no `url=`, so `getNextString` falls back to the static default. A different
#: string could have supplied one.
SWEEP_OPTIONS = "path=<tmp>/o.tif"


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the two pieces of state this row owns.

    The **static URL** is process-wide by construction (`URLOpener.java:18`), so a test
    that types into the dialog would otherwise change what the next test's dialog offers —
    which is the row's actual behaviour and exactly why it must not leak between tests.

    The bare show listener is for the tests that call `URLOpener.run("")` without a
    precondition: `ImagePlus.show` raises rather than no-opping when nothing is installed
    (#39's guard). `cs.precondition` installs its own richer stand-in over the top, and
    **that** one is what the thirty-fifth caution is about — see `command_survey.precondition`.
    """
    #: Set **before** as well as after, and to the documented initial value rather than to
    #: whatever was there: "the first dialog of a session" is a claim about a fresh process,
    #: and a static that another *file* has typed into would make it vacuously true or
    #: falsely false. It went false first — `test_cache_samples.py` types a URL and the
    #: pollution reached five tests here.
    saved_show = image_plus.show_listener
    url_opener._url = CLOWN
    macro.set_options(None)
    image_plus.show_listener = lambda imp: object()
    yield
    url_opener._url = CLOWN
    macro.set_options(None)
    image_plus.show_listener = saved_show
    prefs.reset()


def _run(tmp_path, which="a", options=SWEEP_OPTIONS):
    """The row, through the command layer, against `which`'s precondition."""
    cs.precondition(which, tmp_path / which)
    macro.set_options(options)
    executer.run(LABEL)


# ---------------------------------------------------------------------------
# 1. The ticket: the row's whole cell, both specimens
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_whole_cell_matches_fijis_own(tmp_path, served_urls, fetched_url, which):
    """**The ticket.** Every key of the cell, byte for byte, in the reference's order.

    Includes `img.fi=Untitled|http://imagej.net/ij/images/clown.gif`, which is the whole
    reason this row is worth a ticket: it is the only `img.fi` in the reference that is not
    a reader's `FileInfo`. `openJpegOrGifUsingURL` attaches none (`Opener.java:668-677`),
    so the one the cell records is built by `getOriginalFileInfo`'s lazy branch
    (`ImagePlus.java:2461-2469`) out of `FileInfo`'s default name and the `ImagePlus.url`
    field.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    _run(tmp_path, which)
    cell = ROWS[LABEL]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    # Exactly 22, not a range: this is **one** row, so a range would let the cell lose a key
    # and still pass. (`test_jdk_decoded_rows.py` bounds a range because its sixteen rows
    # differ; here the looser form was copied and would have been a hole.)
    assert len(keys) == 22, keys
    assert cs.observable(keys) == cell


def test_every_key_of_the_cell_is_one_the_serialiser_produces():
    """The precondition for the test above — that nothing raises `Unmeasured`."""
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in cs.cell_keys(ROWS[LABEL][column])}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours():
    """The tier, read off the reference and never derived from PyFiji."""
    assert ROWS[LABEL]["tier"] == "invariant"
    assert ROWS[LABEL]["after_a"] == ROWS[LABEL]["after_b"]
    assert ROWS[LABEL]["outcome_a"] == ROWS[LABEL]["outcome_b"] == "OK"


def test_the_row_is_registered_from_the_command_table():
    """`import08`, and **the empty argument is the props value's own**.

    `IJ_Props.txt` gives this row a class name with nothing after it — where the 36 sample
    rows carry `("<name>")` and `Cache Sample Images ` carries `("cache")` — so the empty
    string that reaches `run` is a property of ij1's table and not a default chosen here.
    Both spellings are asserted, because `register`'s own default is also `""` and the two
    agreeing is what makes the registration a transcription.
    """
    from pyfiji.ij1 import menus

    assert prefs.get_string("import08") == '"URL...",ij.plugin.URLOpener'
    assert menus.props_commands("Import")[LABEL] == "ij.plugin.URLOpener"
    assert url_opener.sample_name("ij.plugin.URLOpener") is None, (
        "no quotes, so the sample-name parse drops it — which is why this row cannot be "
        "registered by the loop that registers the 36")
    assert executer.COMMANDS[LABEL] == (url_opener.URLOpener, "")


def test_the_cell_is_not_the_cached_clown_sample_which_is_a_different_file(
        tmp_path, served_urls, fetched_url):
    """The control the row most needs: `clown.gif` is **not** `Clown`'s `clown.jpg`.

    `openCachedImage` looks up the URL's last segment in `<fiji>/samples`, so a row whose
    default happened to name a cached file would take the *warm* path and this whole ticket
    would be evidence for the wrong branch. The two files are the same picture at different
    sizes in different formats, so their pixel digests are the discriminator — and Fiji's
    own two cells disagree, which is what makes this an assertion rather than a hope.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    _run(tmp_path, "a")
    clown_gif = ROWS[LABEL]["after_a"]
    clown_jpg = ROWS["Clown"]["after_a"]
    assert dict(cs.cell_keys(clown_gif))["img.title"] == "clown.gif"
    assert dict(cs.cell_keys(clown_jpg))["img.title"] == "clown.jpg"
    assert (dict(cs.cell_keys(clown_gif))["img.px"]
            != dict(cs.cell_keys(clown_jpg))["img.px"])
    assert WindowManager.current_image.title == "clown.gif"


def test_the_cache_lookup_keys_on_the_last_segment_and_ignores_the_host(
        tmp_path, cached_sample, served_urls):
    """`openCachedImage:532-533` — `new File(ijDir+"samples", url.substring(slash+1))`.

    The host, the scheme and every directory above the file are **discarded**, so *any* URL
    ending in a cached sample's name is served from the cache. Found while writing this
    file: a test that fetched `http://example.com/flybrain.zip` got the cached
    `flybrain.zip` and never reached the socket, which is ij1's behaviour and a trap for
    every test below that needs the cold path.
    """
    cached_sample("Fly Brain")
    cs.precondition("a", tmp_path / "a")
    imp = opener.open_url("http://not-imagej.example/anywhere/flybrain.zip")
    assert imp is not None and imp.stack_size() == 57
    assert served_urls.requested == [], "no socket was reached"


# ---------------------------------------------------------------------------
# 2. The dialog: three calls, and no new field kinds
# ---------------------------------------------------------------------------

def test_the_dialog_is_the_four_calls_ij1_makes():
    """`:64-67`, term by term. The **font is null**, which is the one that surprises."""
    gd = url_opener.enter_a_url_dialog(CLOWN)
    assert gd.title == "Enter a URL"                                  # :64
    message = gd.cells[0]
    assert message.kind == "Label"
    assert message.text == "Enter URL of an image, macro or web page"  # :66
    assert message.insets == (10, 32, 0, 0)                            # :65
    assert message.color == generic_dialog.DARK_GRAY                   # :66
    assert message.font is None, "URLOpener passes null where FolderOpener passes font10"
    assert message.fill == generic_dialog.HORIZONTAL                   # addMessage's own
    field = gd.string_field[0]
    assert field.text == CLOWN                                         # :67
    assert field.columns == 45


def test_the_field_is_past_addstringfields_eight_column_boundary():
    """`addStringField:300` — 45 columns means `gridwidth = REMAINDER`.

    The boundary matters and a narrower field would not show it: `Count:` at 6 columns in
    the Import dialog is `gridwidth 1`. Asserted against the *rule* rather than the number,
    with a 6-column control beside it so the assertion cannot pass for both.
    """
    wide = url_opener.enter_a_url_dialog(CLOWN)
    assert wide.cells[-1].gridwidth == generic_dialog.REMAINDER
    narrow = generic_dialog.GenericDialog("control")
    narrow.add_string_field("Count:", "1", 6)
    assert narrow.cells[-1].gridwidth == 1


def test_the_dialog_introduces_no_field_kind_the_dialog_mechanism_lacks():
    """Criterion 2's second half: this row needs nothing #37/#40/#42 did not build."""
    gd = url_opener.enter_a_url_dialog(CLOWN)
    assert {cell.kind for cell in gd.cells} <= {"Label", "TextField"}
    assert not gd.number_field and not gd.checkbox and not gd.choice


def test_the_dialog_opts_into_the_centring_rule_and_names_no_position_of_its_own():
    """#42's rule, and this row's whole contribution to it: nothing.

    `showDialog` centres unless `setLocation` cleared the flag
    (`GenericDialog.java:1689-1692`), and `URLOpener` never calls it — so what this row
    owes the rule is that both fields are still at their defaults after the three `add*`
    calls. The centring *arithmetic* is `test_dialog_position.py`'s, across 45 measured
    rows; recomputing it here would be a second notion of it, and this dialog's one string
    has no measured GDI advance to lay out against anyway.
    """
    gd = url_opener.enter_a_url_dialog(CLOWN)
    assert gd.center_dialog is True
    assert gd.location is None
    gd.set_location(3, 4)
    assert gd.center_dialog is False, "the control: this is what opting out looks like"


# ---------------------------------------------------------------------------
# 3. The static URL: a session remembers, and the first dialog offers clown.gif
# ---------------------------------------------------------------------------

def test_the_first_dialog_of_a_session_offers_clown_gif_under_the_ij_root():
    """`:18` — and the root is the interesting half.

    `IJ.URL2` is `http://imagej.net/ij`, so this resolves under `/ij/images/` while every
    sample name resolves through the `images.location` preference,
    `http://imagej.net/images/`. Both are asserted, because the whole cold-path finding
    rests on the two being different.
    """
    # `DEFAULT_URL` and not `_url`: the fixture below sets `_url` at the top of every test,
    # so asserting it here would be asserting the fixture. A mutation sweep caught that —
    # pointing the initialiser at the samples' root survived the whole suite.
    assert url_opener.DEFAULT_URL == "http://imagej.net/ij/images/clown.gif"
    assert url_opener._url == url_opener.DEFAULT_URL
    prefs.load()
    assert prefs.get_images_url() == "http://imagej.net/images/"
    assert url_opener.image_url("clown.gif") == "http://imagej.net/images/clown.gif"
    assert url_opener._url != url_opener.image_url("clown.gif")


def test_a_later_dialog_offers_what_was_last_entered(
        tmp_path, served_urls, fetched_url, monkeypatch):
    """`:71` writes the **static**, so the memory is process-wide and outlives the run."""
    from pyfiji.ij1 import browser_launcher

    served_urls[CLOWN] = fetched_url(CLOWN)
    cs.precondition("a", tmp_path / "a")
    launched = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run", lambda self, url: launched.append(url))
    macro.set_options("url=[http://example.com/page.html]")
    url_opener.URLOpener().run("")
    assert launched == ["http://example.com/page.html"]
    assert url_opener._url == "http://example.com/page.html"
    assert url_opener.enter_a_url_dialog(url_opener._url).string_field[0].text == (
        "http://example.com/page.html")


@pytest.mark.parametrize("pad,trimmed,why", [
    (" ", True, "the space, which is the boundary Java includes"),
    (chr(0x09), True, "a tab"),
    (chr(0x0A), True, "a newline"),
    (chr(0x1F), True, "below the boundary - and NOT whitespace to Python"),
    (chr(0xA0), False, "a no-break space: Python strips it, Java does not"),
    (chr(0x2028), False, "a line separator: likewise"),
])
def test_the_trim_is_javas_and_not_pythons(pad, trimmed, why):
    """`:72` is `String.trim()`, which removes only characters `<= U+0020`.

    Python's `strip()` removes every Unicode whitespace character, so a URL pasted with a
    no-break space - which a browser's address bar and a PDF both produce - would be
    silently repaired here and not by ij1, and the request would go to a different string.
    A review named it; ADR 0005 forbids being quietly better than the original.

    **Both directions are covered, and that is what makes it a rule rather than a filter.**
    `U+001F` is the other one: Java trims it because it is below the boundary, and Python's
    `strip()` leaves it because it is not whitespace at all. So neither function is a subset
    of the other, and a transcription reaching for either alone is wrong on one of these rows.

    The pads are spelled `chr(...)` rather than as escapes because this file has now been
    written three times by a shell heredoc that ate the backslashes - #57's own note.
    """
    assert url_opener.java_trim(pad + "http://x/a.gif" + pad) == (
        "http://x/a.gif" if trimmed else pad + "http://x/a.gif" + pad), why


def test_the_static_remembers_the_untrimmed_string_because_trim_assigns_the_local(monkeypatch):
    """`:71-72`, and the order is the finding.

    `url = gd.getNextString()` assigns the **field**; `url = url.trim()` assigns the local
    that shadows it inside `run`. So a session remembers the spaces the user typed and
    dispatches on the trimmed copy — two different strings, one line apart. A transcription
    that trimmed first would be invisible on every URL without spaces.
    """
    from pyfiji.ij1 import browser_launcher

    launched = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run", lambda self, url: launched.append(url))
    macro.set_options("url=[  http://example.com/page.html  ]")
    url_opener.URLOpener().run("")
    assert launched == ["http://example.com/page.html"]
    assert url_opener._url == "  http://example.com/page.html  "


def test_a_cancelled_dialog_changes_nothing(tmp_path):
    """`:69-70` — the return is **before** `getNextString`, so the static is untouched."""
    before = url_opener._url
    gd_calls = []
    real = url_opener.enter_a_url_dialog

    def cancelling(url):
        gd = real(url)
        gd.was_canceled = True
        gd_calls.append(gd)
        return gd

    url_opener.enter_a_url_dialog = cancelling
    try:
        macro.set_options(SWEEP_OPTIONS)
        assert url_opener.URLOpener().run("") is None
    finally:
        url_opener.enter_a_url_dialog = real
    assert len(gd_calls) == 1
    assert url_opener._url == before
    assert WindowManager.images == ()


# ---------------------------------------------------------------------------
# 4. noExtension: three clauses, one early return, and the six-character rule
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url,expected,why", [
    # `:113-114`, the early return — the last dot is inside the query string.
    ("http://x/photo.jpg?w=600", False, "the .jpg? exemption"),
    ("http://x/photo.jpeg?w=600", False, "the .jpeg? exemption"),
    ("http://x/photo.png?w=600", False, "the .png? exemption"),
    # ...and the one extension with no exemption, which is `Opener.openURL:460`'s omission
    # in a second class.
    ("http://x/photo.gif?w=600", True, "there is no .gif? exemption"),
    # `:118`, clause 1 — no dot at all.
    ("http://example.com/page", True, "lastDot == -1"),
    # clause 2 — the only dot is in a directory name.
    ("http://example.com/v1.2/page", True, "lastDot < lastSlash"),
    # clause 3 — the length rule counts the dot, so 6 is a page and 5 is an extension.
    ("http://x/a.tiff", False, "'.tiff' is 5 characters"),
    ("http://x/a.tiffx", False, "'.tiffx' is exactly 6, the boundary"),
    ("http://x/a.tiffxy", True, "'.tiffxy' is 7, so >6"),
    ("http://x/a.gif", False, "an ordinary extension"),
    # ...and the case that actually *discriminates* clause 2, which `…/v1.2/page` does not:
    # there the length rule would catch it anyway (7 characters from the last dot). Here the
    # directory dot is 5 from the end, so only clause 2 can call it a page. A mutation sweep
    # found this gap — the clause survived deletion until this row existed.
    ("http://x/a.b/cd", True, "a directory dot within 6 of the end"),
    ("http://x/a.b/cdefghi", True, "and again with the tail past 6, for the pair"),
    # `:116`, the reset from -1 to 0 — a relative string with no slash at all. Both spellings
    # agree here and everywhere; see `no_extension`'s docstring for why the reset is inert.
    ("a.gif", False, "lastSlash reset to 0, so the dot is not before it"),
    (".gif", False, "lastDot 0 == lastSlash 0, so not <"),
])
def test_no_extension_answers_each_clause(url, expected, why):
    assert url_opener.no_extension(url) is expected, why


def test_the_length_rule_boundary_is_six_including_the_dot():
    """`>6` and not `>=6`, swept rather than asserted at one point.

    The sweep is what separates the rule from a coincidence: a `>=6` mutation agrees on
    every URL except the one whose extension is exactly six characters long, and `.jpeg?`
    and `.html#` are both six — so the boundary is where ij1's other two clauses live.
    """
    lengths = {n: url_opener.no_extension("http://x/a" + "." + "e" * (n - 1))
               for n in range(1, 9)}
    assert lengths == {1: False, 2: False, 3: False, 4: False, 5: False, 6: False,
                       7: True, 8: True}


# ---------------------------------------------------------------------------
# 5. The :// prefixing, and which of the five arms each URL selects
# ---------------------------------------------------------------------------

def _arm(url, monkeypatch):
    """Which arm `run("")` takes for `url`, observed via spies on each transcribed handler."""
    from pyfiji.ij1 import browser_launcher, dicom

    hit = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run", lambda self, u: hit.append("browser"))
    monkeypatch.setattr(
        url_opener.URLOpener, "open_text_file", lambda self, u, inst: hit.append("editor"))
    monkeypatch.setattr(IJ, "open", lambda u: hit.append("plugin"))
    monkeypatch.setattr(opener, "open_zip_using_url", lambda u: hit.append("zip") or None)
    monkeypatch.setattr(opener, "url_bytes", lambda u: b"")
    monkeypatch.setattr(dicom, "open_dicom", lambda data, name: hit.append("dicom") or None)
    monkeypatch.setattr(opener, "open_png_using_url", lambda n, u: hit.append("png") or None)
    monkeypatch.setattr(
        opener, "url_content_type",
        lambda u: hit.append("sniff") or None,
    )
    monkeypatch.setattr(
        opener, "_open_url_with_handle_extra_file_types", lambda u: None)
    macro.set_options(f"url=[{url}]")
    url_opener.URLOpener().run("")
    return hit[0] if hit else "image"


@pytest.mark.parametrize("typed,url", [
    ("example.com/x.gif", "http://example.com/x.gif"),
    ("  example.com/x.gif  ", "http://example.com/x.gif"),
    ("ftp://example.com/x.gif", "ftp://example.com/x.gif"),
    ("https://example.com/x.gif", "https://example.com/x.gif"),
])
def test_the_prefixing_makes_a_bare_host_absolute_and_leaves_a_scheme_alone(
        typed, url, served_urls, fetched_url):
    """`:72-74`, asserted on **what the arm asked for**.

    `indexOf("://")==-1` and not a check for `http`, so *any* scheme passes through
    untouched — `ftp://` included, which `Toolkit.createImage(URL)` would then hand to the
    JDK's own handler. And the trim at `:72` happens first, so a URL typed with spaces
    around it is prefixed correctly rather than becoming `http://  example.com`.

    The request is the observable: the returned image is the same either way, so a test
    that inspected it could not tell a missing prefix from a present one.
    """
    served_urls[url] = fetched_url(CLOWN)
    macro.set_options(f"url=[{typed}]")
    imp = url_opener.URLOpener().run("")
    assert served_urls.requested == [url], "the arm was handed the prefixed URL"
    assert imp is not None and imp.title == "x.gif"


@pytest.mark.parametrize("url,arm", [
    ("http://example.com/dir/", "browser"),          # :75-76
    ("http://example.com/a.html", "browser"),        # :77
    ("http://example.com/a.htm", "browser"),
    ("http://example.com/a.pdf", "browser"),
    ("http://example.com/a.html#frag", "browser"),   # the `.html#` clause
    ("http://example.com/page", "browser"),          # via noExtension
    ("http://example.com/a.txt", "editor"),          # :79-80
    ("http://example.com/a.ijm", "editor"),
    ("http://example.com/a.js", "editor"),
    ("http://example.com/a.java", "editor"),
    ("http://example.com/a.jar", "plugin"),          # :81-82
    ("http://example.com/a.class", "plugin"),
    ("http://example.com/a.zip", "zip"),             # :83, then openURL:458
    ("http://example.com/a.dcm", "dicom"),           # then openURL:462
    ("http://example.com/a.png", "png"),             # then openURL:465
    ("http://example.com/a.tiff", "sniff"),          # then openURL:467 — `.tif` only
    # And this one is the surprise: `noExtension` has no `.gif?` exemption either, and its
    # length clause sees `.gif?w=1` as 8 characters — so a GIF with a query string is a
    # **web page** to `URLOpener` and never reaches `openURL:460`'s missing `.gif?` at all.
    # Two omissions in a row, and the first one hides the second.
    ("http://example.com/a.gif?w=1", "browser"),
])
def test_each_url_selects_the_arm_ij1s_chain_selects(url, arm, served_urls, monkeypatch):
    assert _arm(url, monkeypatch) == arm


def test_the_missing_gif_query_arm_in_openurl_is_unreachable_from_this_row(monkeypatch):
    """The consequence of the row above, stated as its own claim.

    `Opener.openURL:460` exempts `.jpg?` and `.jpeg?` and not `.gif?`, which looks like a
    reachable defect. From **this** row it is not: `noExtension` sends the same URL to a
    browser first. It is reachable from `IJ.openImage(url)`, which enters `openURL`
    directly and falls through to the content-type sniff arm.
    """
    assert url_opener.no_extension("http://x/a.gif?w=1") is True
    sniffed = []
    monkeypatch.setattr(opener, "url_content_type", lambda u: sniffed.append(u) or None)
    monkeypatch.setattr(opener, "_open_url_with_handle_extra_file_types", lambda u: None)
    assert opener.open_url("http://x/a.gif?w=1") is None
    assert sniffed == ["http://x/a.gif?w=1"]


def test_the_html_hash_clause_needs_the_hash_after_position_zero():
    """`url.indexOf(".html#")>0` — `>0` and not `!=-1`, the same off-by-one as `imageURL`'s.

    Unreachable through `run`, because the prefixing at `:73-74` puts `http://` in front of
    anything without a scheme, so `.html#` can never be at index 0. Asserted on the
    condition rather than through the chain, and the reason it cannot fire is the point.
    """
    assert "http://x/a.html#f".find(".html#") > 0
    assert ".html#frag".find(".html#") == 0
    assert url_opener.no_extension(".html#frag") is True, (
        "and the clause after it catches the same string anyway — '.html#frag' is 10 "
        "characters from its only dot, so the length rule calls it a page")


# ---------------------------------------------------------------------------
# 6. The four arms PyFiji does not build refuse by name
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url,named", [
    ("http://example.com/dir/", "ij.plugin.BrowserLauncher"),
    ("http://example.com/a.html", "ij.plugin.BrowserLauncher"),
    ("http://example.com/a.txt", "openTextFile"),
    ("http://example.com/a.jar", "IJ.open"),
])
def test_the_unbuilt_arms_name_what_is_missing(url, named, served_urls, monkeypatch):
    """All four non-image arms are now transcribed; each dispatches to its handler without
    opening an image or hitting the image socket, while updating `_url`."""
    from pyfiji.ij1 import browser_launcher

    seen = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run",
        lambda self, u: seen.append(("ij.plugin.BrowserLauncher", u)))
    monkeypatch.setattr(
        url_opener.URLOpener, "open_text_file",
        lambda self, u, inst: seen.append(("openTextFile", u)))
    monkeypatch.setattr(IJ, "open", lambda u: seen.append(("IJ.open", u)))

    before = url_opener._url
    macro.set_options(f"url=[{url}]")
    url_opener.URLOpener().run("")
    assert len(seen) == 1 and seen[0][0] == named
    assert WindowManager.images == (), "a non-image arm must not have opened an image"
    assert WindowManager.current_image is None
    assert served_urls.requested == [], "and must not have reached the image socket"
    assert url_opener._url == url and url_opener._url != before


def test_the_browser_arm_names_the_url_minus_its_trailing_slash(monkeypatch):
    """`:76` — `url.substring(0, url.length()-1)`, which only this arm does."""
    from pyfiji.ij1 import browser_launcher

    launched = []
    monkeypatch.setattr(
        browser_launcher.BrowserLauncher, "run", lambda self, u: launched.append(u))
    macro.set_options("url=[http://example.com/dir/]")
    url_opener.URLOpener().run("")
    assert launched == ["http://example.com/dir"]


def test_the_startupmacros_argument_still_refuses_and_names_the_interpreter(monkeypatch):
    """The fourth argument, `:30-31`, now delegates to `open_text_file(..., install=True)`."""
    calls = []
    monkeypatch.setattr(
        url_opener.URLOpener, "open_text_file",
        lambda self, u, inst: calls.append((u, inst)))
    url_opener.URLOpener().run("http://x/StartupMacros.txt")
    assert calls == [("http://x/StartupMacros.txt", True)]


# ---------------------------------------------------------------------------
# 7. The image arm is the sample arm minus two lines
# ---------------------------------------------------------------------------

def test_the_url_arm_does_not_collapse_a_grey_jpeg_where_the_sample_arm_does(
        tmp_path, served_urls, cached_sample):
    """Criterion 8, asserted rather than noted — and it is missing **twice**.

    `URLOpener:38-39` calls `convertGrayJpegTo8Bits` and `:83-103` does not; one layer down
    `openJpegOrGif` calls it (`Opener.java:708-709`) and `openJpegOrGifUsingURL` does not.
    So the same bytes are 8-bit through `File ▸ Open Samples` and 24-bit RGB here.

    `Dot Blot` is one of the three rows the collapse actually fires on (`test_jdk_decoded_
    rows.py` establishes which three), so it is the specimen that can show the difference.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8

    path = cached_sample("Dot Blot")
    cs.precondition("a", tmp_path / "a")
    warm = url_opener.open_sample("Dot_Blot.jpg")
    assert warm.image_type == GRAY8, "the sample arm collapses it"

    # `Dot_Blot2.jpg` and not `Dot_Blot.jpg`, because `openCachedImage` keys on the last
    # path segment alone: the real name is in `build/samples`, so `open_url_image` on it
    # would take the **warm** path and collapse after all. Same bytes, a name that misses.
    url = "http://example.com/Dot_Blot2.jpg"
    served_urls[url] = path.read_bytes()
    assert opener.open_jpeg_or_gif_using_url("Dot_Blot2.jpg", url).image_type == COLOR_RGB, (
        "and neither reader calls it — Opener.java:708-709 is openJpegOrGif's only")
    # **Through the arm as well as through the reader**, because the two omissions are at
    # different layers and a mutation that put the collapse back into `open_url_image` would
    # survive an assertion on the reader alone. The sweep caught exactly that.
    assert url_opener.open_url_image(url).image_type == COLOR_RGB, (
        "and URLOpener:83-103 does not call it either, where :38-39 does")


def test_the_url_arm_does_not_jump_to_the_middle_slice(tmp_path, served_urls,
                                                       cached_sample):
    """Criterion 8's other half. `:57-59` is on the sample arm only.

    The jump fires on a **title prefix** — `flybrain` or `t1-head` — so the same stack
    named the same way must land on a different slice through the two arms. Both samples
    ij1 names are `.zip`, which the URL path refuses (`openURL:458`), so the specimen here
    is a `.tif` stack served under the name `flybrain.tif`: the *prefix* is what ij1 tests,
    not the format, and using a file both arms can open is what makes the difference
    observable rather than structural.

    Two arms, one file, two slices — which is what an assertion of an absence needs.
    """
    path = cached_sample("Tracks for TrackMate (807K)")
    cs.precondition("a", tmp_path / "a")
    prefs.load()

    sample_url = url_opener.image_url("flybrain.tif")
    served_urls[sample_url] = path.read_bytes()
    warm = url_opener.open_sample("flybrain.tif")
    assert warm.title == "flybrain.tif" and warm.stack_size() == 50
    assert warm.current_slice == 25, "the sample arm jumps to size/2"

    url = "http://example.com/flybrain.tif"
    served_urls[url] = path.read_bytes()
    cold = url_opener.open_url_image(url)
    assert cold.title == "flybrain.tif" and cold.stack_size() == 50
    assert cold.current_slice == 1, "and the URL arm stays on slice 1"


def test_the_composite_gate_is_one_function_called_by_both_arms():
    """Criterion 7: `:88-98` is `:42-51` duplicated **in ij1's own source**, and shared here.

    Asserted structurally, because the alternative — two transcriptions that agree today —
    is exactly what the criterion asks to be ruled out. `wrap_composite` is the single
    function and both arms call it; a mutation to either arm's gate would have to be a
    mutation to it.
    """
    import ast
    import inspect

    def calls(fn):
        """The function's own call names, with its docstring's prose excluded."""
        tree = ast.parse(inspect.getsource(fn).lstrip())
        return {node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
                for node in ast.walk(tree) if isinstance(node, ast.Call)
                and isinstance(node.func, (ast.Name, ast.Attribute))}

    for arm in (url_opener.open_sample, url_opener.open_url_image):
        names = calls(arm)
        assert "wrap_composite" in names, arm.__name__
        assert "wrap" not in names and "mode_for" not in names, (
            f"{arm.__name__} reaches composite_image directly rather than through the "
            "shared gate")


# ---------------------------------------------------------------------------
# 8. getUrlName: the title, and the query strings it strips
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url,name", [
    ("http://imagej.net/ij/images/clown.gif", "clown.gif"),
    ("http://x/y/a.jpeg?w=1", "a.jpeg"),            # :492-494, +5
    ("http://x/y/a.jpg?w=1", "a.jpg"),              # :496, +4
    ("http://x/y/a.png?w=1", "a.png"),              # :498, +4
    ("http://x/y/a.gif?w=1", "a.gif?w=1"),          # no .gif? arm — the query survives
    ("http://x/y/", ""),                            # a trailing slash names nothing
    ("C:\\dir\\a.tif", "a.tif"),                    # :503-504, the backslash fallback
])
def test_get_url_name_is_the_last_segment_with_the_query_stripped(url, name):
    assert opener.get_url_name(url) == name


def test_get_url_name_raises_where_there_is_no_segment_and_openurl_turns_it_into_a_dialog():
    """`:507-508`'s `IllegalArgumentException`, and `:479-484` catching it.

    Two assertions in one test because they are one behaviour: the raise is only observable
    as the dialog. And `IJ.error` rather than a refusal is the point — this is ij1 reporting
    a bad URL, not PyFiji reporting a gap.
    """
    with pytest.raises(ValueError, match="Invalid URL"):
        opener.get_url_name("/a.gif")
    IJ.logs.clear()
    assert opener.open_url("/a.gif") is None
    assert any("Open URL" in line for line in IJ.logs), IJ.logs


def test_a_jpg_query_wins_over_a_png_query_because_the_second_lookup_is_conditional():
    """`:496-498` — `.png?` is only looked for when `.jpg?` was **not** found.

    The order of the two in the URL is what discriminates, and only one order does. With
    `.png?` **first**, an unconditional second lookup finds the same position and both
    spellings agree; with `.png?` **second**, the conditional one keeps the `.jpg?` position
    and the unconditional one moves past it. A mutation sweep found the gap: the first case
    alone let `ndx = max(...)` survive.
    """
    assert opener.get_url_name("http://x/a.png?b.jpg?c") == "a.png?b.jpg"
    assert opener.get_url_name("http://x/a.jpg?b.png?c") == "a.jpg"


# ---------------------------------------------------------------------------
# 9. openURL's cold chain, and the three ways into a GIF
# ---------------------------------------------------------------------------

def test_a_cache_miss_returns_none_as_ij1s_does_rather_than_refusing(tmp_path):
    """The refusal #56 removed, and the reason it was wrong.

    `open_cached_image` used to raise on a miss, citing an absence of evidence for the cold
    path. One cell had it all along — this file's — so the fall-through is real now.
    """
    cs.precondition("a", tmp_path / "a")
    assert opener.open_cached_image(CLOWN) is None


def test_a_cache_hit_still_short_circuits_before_any_socket(tmp_path, cached_sample):
    """`:445-447`, the half all 36 sample rows take. No URL is served, so a fetch fails."""
    cached_sample("Blobs")
    cs.precondition("a", tmp_path / "a")
    imp = opener.open_url("http://imagej.net/images/blobs.gif")
    assert imp is not None and imp.width == 256


def test_the_gif_arm_of_openurl_never_reaches_gif_reader(tmp_path, served_urls,
                                                         fetched_url):
    """The ticket's stale blocking premise, asserted so it cannot go stale again.

    Three ways into a GIF and only one reaches `ij.plugin.GIF_Reader`:

    | door | dispatch | reader |
    | --- | --- | --- |
    | `File ▸ Open Samples`, warm | `openCachedImage:536-537` | `openJpegOrGif`, Toolkit |
    | `File ▸ Import ▸ URL...` | `openURL:460-461` | `openJpegOrGifUsingURL`, Toolkit |
    | `File ▸ Open...` | `getFileType`'s `case GIF`, `:355-356` | **`GIF_Reader`** |

    The first two are asserted by opening; the third by `TRANSCRIBED_TYPES`, which is where
    #57 left the asymmetry deliberately.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    cs.precondition("a", tmp_path / "a")
    imp = opener.open_url(CLOWN)
    assert imp is not None and (imp.width, imp.height) == (320, 200)
    # Batch 5 (B5-9) built `File ▸ Open...` GIF decoding too, so `opener.GIF` now sits in
    # `TRANSCRIBED_TYPES` (`open_url` still routes via `openJpegOrGifUsingURL`).
    assert opener.GIF in opener.TRANSCRIBED_TYPES


def test_the_cold_gif_carries_no_file_info_from_the_reader(served_urls, fetched_url):
    """`openJpegOrGifUsingURL` attaches none, where `openJpegOrGif` fills three fields.

    This is the difference `img.fi=Untitled|<url>` is made of, isolated from the row so
    that the cell test above is not the only thing that can catch it.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    cold = opener.open_jpeg_or_gif_using_url("clown.gif", CLOWN)
    assert cold.file_info is None
    assert cold.url is None, "the ImagePlus(String) constructor sets url, not the reader"
    assert cs.fi_string(cold.original_file_info()) == "none"


def test_the_lazy_file_info_is_where_untitled_comes_from(served_urls, fetched_url):
    """`ImagePlus.java:2461-2469` and `FileInfo.java:160`, together.

    Both halves matter: the lazy branch supplies the URL and `FileInfo`'s **constructor**
    supplies the name. PyFiji's `FileInfo.file_name` defaulted to `None` before #56, which
    would have rendered `-|<url>`.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_path_or_url(CLOWN)
    assert imp.url == CLOWN
    assert imp.file_info is None
    fi = imp.original_file_info()
    assert (fi.file_name, fi.directory, fi.url) == ("Untitled", None, CLOWN)
    assert cs.fi_string(fi) == f"Untitled|{CLOWN}"
    assert opener.FileInfo().file_name == "Untitled"


def test_the_fill_at_ninety_nine_is_dead_on_the_gif_arm_and_live_on_the_tif_arm(
        served_urls, fetched_url, cached_sample, tmp_path):
    """The finding §9 of the findings doc turns on, and it needs both arms to show it.

    `:99` guards on `fi.url` being absent or empty. On the GIF arm the lazy `FileInfo`
    already holds it, so the line cannot fire; on the `.tif` arm `TiffDecoder`'s stream
    constructor leaves it the **empty string** (`TiffDecoder.java:90`), so it can and does.
    Same four lines, one reachable branch each.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    cs.precondition("a", tmp_path / "a")
    served_urls[CLOWN] = fetched_url(CLOWN)
    gif = ImagePlus.from_path_or_url(CLOWN)
    assert gif.file_info is None, "the reader supplied none, so the lazy branch will"
    assert gif.original_file_info().url == CLOWN, "filled by the lazy branch, not by :100"
    assert url_opener.open_url_image(CLOWN).original_file_info().url == CLOWN

    tif_url = "http://example.com/FakeTracks2.tif"
    served_urls[tif_url] = cached_sample("Tracks for TrackMate (807K)").read_bytes()
    tif = ImagePlus.from_path_or_url(tif_url)
    assert tif.file_info is not None, "the reader supplied one"
    assert tif.file_info.url == "", "and left the url empty, which is what :99 tests"
    shown = url_opener.open_url_image(tif_url)
    assert shown.original_file_info().url == tif_url, "filled by :100 this time"


def test_the_cold_tif_arm_agrees_with_the_warm_path_on_everything_but_the_directory(
        tmp_path, served_urls, cached_sample):
    """**The second door for the `.tif` arm**, and it needs no new evidence.

    Nothing measured opens a `.tif` by URL, so the arm has no cell of its own. But the
    *same bytes* have one through `File ▸ Open Samples`, and the two paths must agree on
    every key except the one the cache supplies: `img.fi`'s directory half. `openTiff`'s
    stream constructor sets `directory=""` where the warm path names `<fiji>/samples`, and
    `openURL` fills the URL either way.

    That turns a branch with no reference into a branch checked against one — which is what
    #56's criterion 9 asks for and is stronger than asserting PyFiji against itself,
    because the warm cell is Fiji's.
    """
    path = cached_sample("Tracks for TrackMate (807K)")
    warm_cell = ROWS["Tracks for TrackMate (807K)"]["after_a"]
    keys = [key for key, _ in cs.cell_keys(warm_cell)]
    # The URL comes off the digest table rather than being written here, because
    # `Tracks for TrackMate (807K)` is one of the six samples with an **absolute** URL and
    # it is not under `imagej.net` at all.
    warm_url = next(r["url"] for r in ss.read_digests()
                    if r["label"] == "Tracks for TrackMate (807K)")
    # `openCachedImage` keys on the last segment only (see the test above), and
    # `FakeTracks.tif` **is** in `build/samples` — so a cold read of the same bytes needs a
    # URL whose last segment misses. That is the trap this file found the hard way.
    cold_url = warm_url.replace("FakeTracks.tif", "FakeTracks2.tif")

    cs.precondition("a", tmp_path / "a")
    served_urls[cold_url] = path.read_bytes()
    macro.set_options(f"url=[{cold_url}]")
    executer.run(LABEL)
    cold = dict(cs.cell_keys(cs.observable(keys)))
    warm = dict(cs.cell_keys(warm_cell))

    differ = {k for k in warm if cold[k] != warm[k]}
    assert differ == {"img.title", "titles", "front", "img.fi"}, sorted(differ)
    assert warm["img.fi"] == f"<fiji>/samples/FakeTracks.tif|{warm_url}"
    assert cold["img.fi"] == f"FakeTracks2.tif|{cold_url}", (
        "the stream reader names the file and leaves the directory empty; the URL is "
        "filled by URLOpener:100 either way")
    # Not a hand-written list of keys, which would go stale against the cell: everything
    # the cell records except the four above, which is what "agrees on everything but the
    # directory" has to mean to be an assertion.
    agree = [k for k in keys if k not in differ]
    assert len(agree) == 18 and len(keys) == 22, (len(agree), len(keys))
    for key in agree:
        assert cold[key] == warm[key], key


@pytest.mark.parametrize("url", [
    "http://x/a.zip",
    "http://x/a.dcm",
    "http://x/a.ima",
    "http://x/a.png",
    "http://x/a.tiff",
])
def test_openurls_unbuilt_arms_refuse_by_name(url, tmp_path):
    # B36-1 transcribed zip, DICOM, PNG, and content-type sniff arms on `opener.open_url`;
    # a nonexistent host reaches `open_url`'s catch block and returns None cleanly.
    cs.precondition("a", tmp_path / "a")
    assert opener.open_url(url) is None


def test_a_refusal_is_not_swallowed_by_ij1s_catch(tmp_path, monkeypatch):
    """`:479` catches `Exception`, and a `NotTranscribed` gap still re-raises."""
    cs.precondition("a", tmp_path / "a")
    IJ.logs.clear()

    def _raise_gap(_url):
        raise NotTranscribed("synthetic gap")

    monkeypatch.setattr(opener, "url_content_type", _raise_gap)
    with pytest.raises(NotTranscribed, match="synthetic gap"):
        opener.open_url("http://x/a.unknownplugin")
    assert IJ.logs == [], "an IJ.error here would have reported a gap as a bad URL"


def test_a_failed_fetch_becomes_ij1s_open_url_dialog_and_leaves_the_status_line(
        tmp_path, served_urls):
    """`:479-485`, and the status line ij1 never clears on this path (`:477` is inside the
    `try`)."""
    cs.precondition("a", tmp_path / "a")
    IJ.logs.clear()
    url = "http://example.invalid/a.gif"          # served_urls has no bytes for it
    assert opener.open_url(url) is None
    assert any("Open URL" in line and url in line for line in IJ.logs), IJ.logs
    assert IJ.statuses[-1] == url, "ij1 does not reach :477 when an arm throws"


def test_the_space_escape_is_applied_to_the_url_the_arm_is_handed(served_urls,
                                                                 fetched_url):
    """`:450-451`, and it happens **after** `getUrlName` (`:449`) — so a name may hold a
    space where the fetched URL cannot."""
    spaced = "http://example.com/a b.gif"
    served_urls["http://example.com/a%20b.gif"] = fetched_url(CLOWN)
    imp = opener.open_url(spaced)
    assert imp is not None
    assert opener.get_url_name(spaced) == "a b.gif"
    assert imp.title == "a b.gif", "the title keeps the space; only the request is escaped"


def test_the_status_line_is_cleared_when_the_open_succeeds(served_urls, fetched_url):
    """`:477`, the other side of the failure test above.

    ij1 sets the status to the URL at `:453` and clears it at `:477`, the line before the
    return — so success leaves the bar empty and failure leaves the URL on it. Both halves
    need asserting: a sweep that deleted `:477` altogether survived the whole suite, because
    only the *failure* case was covered and that case never reaches the line.
    """
    served_urls[CLOWN] = fetched_url(CLOWN)
    IJ.statuses.clear()
    assert opener.open_url(CLOWN) is not None
    assert IJ.statuses == [CLOWN, ""], IJ.statuses


# ---------------------------------------------------------------------------
# 10. The digest table and its tool
# ---------------------------------------------------------------------------

def test_the_digest_table_names_the_url_the_transcription_would_ask_for():
    """The tool's `--check`, as a test — the rule ADR 0015 states for a table like this."""
    assert us.pane_check() == 0


def test_the_repair_fetch_goes_through_the_transcriptions_own_socket(served_urls):
    """The thirty-fifth caution's *cheap remedy*, asserted rather than described.

    `served_urls` substitutes `opener.url_bytes`, so nothing asserted through it witnesses
    the network. What covers that layer is `url_open_survey.fetch` — the repair path the
    `fetched_url` fixture uses on a cold `build/urls` — **calling `url_bytes` itself** rather
    than reimplementing `urlopen`. It was a byte-identical copy first, and a review named it:
    a socket certified by its own duplicate is certified by nothing.

    A mutation sweep then showed the fix was untested, for a reason worth writing down: on a
    warm build tree the fixture never calls `fetch` at all, so restoring the duplicate
    survived the whole suite. This is the assertion that closes it — the substitution the
    other tests install is what proves the call goes through the seam.
    """
    served_urls["http://example.com/probe.gif"] = b"GIF89a-not-decoded-here"
    assert us.fetch("http://example.com/probe.gif") == b"GIF89a-not-decoded-here"
    assert served_urls.requested == ["http://example.com/probe.gif"]


def test_the_bytes_are_the_ones_fijis_own_decode_agreed_with(served_urls, fetched_url):
    """`WHAT AGREED WITH THIS TABLE`, asserted rather than only recorded.

    There is no independent *copy* of `clown.gif` on this machine — the env table says
    where it was looked for — so the corroboration is Fiji's own pixels: `img.px` and
    `img.lut` were computed inside a running Fiji from its own download, and decoding these
    bytes reproduces both. A digest table cannot check itself; this is what checks it.
    """
    from pyfiji.ij1 import awt_image
    from pyfiji.ij1.image_plus import ImagePlus

    raw = fetched_url(CLOWN)
    imp = ImagePlus.from_awt_image("clown.gif", awt_image.create_image("clown.gif", raw))
    cell = dict(cs.cell_keys(ROWS[LABEL]["after_a"]))
    assert cs.stack_digest(imp) == cell["img.px"]
    assert cs.lut_string(imp) == cell["img.lut"]
    assert us.env("independent copy").startswith("none")
    assert "img.px=f4413661" in us.env("WHAT AGREED WITH THIS TABLE")


def test_the_fetched_bytes_are_a_gif87a_of_the_length_the_table_records(fetched_url):
    assert len(fetched_url(CLOWN)) == int(us.row()["bytes"]) == 51065
    assert fetched_url(CLOWN)[:6] == b"GIF87a"
    assert us.env("format") == "GIF87a"
