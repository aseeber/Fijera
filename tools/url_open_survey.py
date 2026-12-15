"""The one file `File ▸ Import ▸ URL...` fetches: get it once, then verify it anywhere.

    python tools/url_open_survey.py --fetch
    python tools/url_open_survey.py --check

`File ▸ Import ▸ URL...` is the only row in #43's whole effect reference that takes
`Opener.openURL`'s **cold** path (`Opener.java:448-486`) — every one of the 36
`File ▸ Open Samples` rows came back from `openCachedImage` before a socket opened. The
dismisser supplied no `url=`, so `getNextString` returned `URLOpener`'s own static default
(`URLOpener.java:18`) and the row fetched `http://imagej.net/ij/images/clown.gif`.

So this tool exists for one URL, and that is the point rather than a limitation: the cell
is thin evidence and a table with one row says so at a glance. `docs/wayfinder/import-url.md`
has the findings.

**Needs the network exactly once.** After `--fetch`, `import-url-digests.tsv` is committed
and `--check` runs offline against the bytes in `build/urls`, which git ignores. Same
arrangement as `samples_survey.py` and for the same reason (`TRACKED_BYTES`): 49.9 KiB is
not much, but a repository is not where fetched inputs live, and one exception invites the
next.

WHY THIS IS NOT A ROW IN `open-samples-digests.tsv`
==================================================
`clown.gif` is **not one of the 36 samples** — the menu's `Clown` row is `clown.jpg`, and
the four cached GIFs are `blobs`, `boats`, `gel` and `particles`. That absence is exactly
what makes the row take the cold path, so folding it into the samples table would put a
non-sample into a table whose count of 36 is asserted, and would file the one piece of
cold-path evidence under the heading *"the warm path"*.

**And it is under a different root.** `IJ.URL2` is `http://imagej.net/ij` (`IJ.java:48`),
so the default resolves under `/ij/images/` while `images.location` — which every sample
name resolves through — is `http://imagej.net/images/`. Two roots on one host. A single
table would have to carry both and could not say which mechanism read which.

WHAT AGREED WITH THIS TABLE, WHICH IS THE QUESTION `measuring.md` INSISTS ON
===========================================================================
A digest table written from the bytes it certifies has agreed with nothing. #48's samples
table had an independent copy to diff against — the 36 files Fiji's own
`Cache Sample Images ` had left in the install. **There is no such copy here**: the ij1
source distribution ships only `about.jpg` and `microscope.gif`, the jar ships no images,
and the install's `samples/` holds `clown.jpg`, a different file.

What corroborates these bytes instead is stronger than a second copy, and is why the env
pane spells it out: **a running Fiji decoded its own download of this URL and recorded the
result**, as `img.px=f4413661` and `img.lut=256:fbb5900f` in `command-effects.tsv`. Decoding
the bytes in `build/urls` reproduces both digests exactly. So the witness is not another
file — it is Fiji's own pixels, which is the thing the bytes are wanted for.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build"
URLS = BUILD / "urls"

DIGESTS = WAYFINDER / "import-url-digests.tsv"
DIGESTS_ENV = WAYFINDER / "import-url-digests-env.tsv"

COLUMNS = ("what", "url", "file", "bytes", "sha256")
ENV_COLUMNS = ("what", "input", "result")

#: The `what` column's one value, and the label of the row that fetches it. Named rather
#: than derived from `url_opener._url`, so that a change to the static default fails the
#: check instead of quietly re-pointing the table at a different file.
STATIC_DEFAULT = "URLOpener.url"
ROW_LABEL = "URL..."


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    """A TSV as dicts, explicit UTF-8 — see `samples_survey._rows` for why the encoding
    is named."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    header = lines[0].split("\t")
    out = []
    for line in lines[1:]:
        if not line:
            continue
        cells = line.split("\t")
        cells += [""] * (len(header) - len(cells))
        out.append(dict(zip(header, cells, strict=False)))
    return out


def read_digests() -> list[dict[str, str]]:
    return _rows(DIGESTS)


def read_digests_env() -> list[dict[str, str]]:
    """The table's provenance, in the `what/input/result` shape every `*-env.tsv` uses."""
    return _rows(DIGESTS_ENV)


def env(what: str) -> str:
    for row in read_digests_env():
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def row(what: str = STATIC_DEFAULT) -> dict[str, str]:
    for r in read_digests():
        if r["what"] == what:
            return r
    raise KeyError(what)


def matches(path: pathlib.Path, r: dict[str, str]) -> str | None:
    """`None` if the file is the bytes the row names, else why not.

    Deliberately the same three questions in the same order as `samples_survey.matches`,
    and deliberately **not** imported from it: that function's rows have a `label` column
    and these have a `what`, so sharing it would mean a parameter naming the key column,
    which is more coupling than six lines are worth. If a third table wants it, that is
    when it becomes one function.
    """
    if not path.exists():
        return "absent"
    data = path.read_bytes()
    if len(data) != int(r["bytes"]):
        return f"{len(data)} bytes, {r['bytes']} expected"
    if hashlib.sha256(data).hexdigest() != r["sha256"]:
        return "digest differs"
    return None


def specimen(what: str = STATIC_DEFAULT) -> pathlib.Path:
    """Where the bytes live in the build tree."""
    return URLS / row(what)["file"]


def fetch(url: str) -> bytes:
    """One file, through **the transcription's own socket**.

    `opener.url_bytes` is `u.openStream()` read whole (`Opener.java:457`), and this calls it
    rather than reimplementing it. That is deliberate and it is the thirty-fifth caution's
    *cheap remedy*: `tests/conftest.py`'s `served_urls` substitutes `url_bytes` for the length
    of a test, so nothing asserted through that fixture witnesses the network — and this
    function is what the companion fixture uses to top up a cold `build/urls`, so the **real**
    `url_bytes` is driven, on the real URL, whenever the tree is not warm.

    It was a byte-identical copy of `url_bytes` first, which a review named: a socket
    certified by its own duplicate is certified by nothing.

    What this adds over calling it directly is the message. `url_bytes` raises whatever
    `urlopen` raises; a fixture has to say *which* URL it could not get, because the answer
    is usually "you are offline" and not "the code is wrong".
    """
    _pyfiji()
    from pyfiji.ij1 import opener

    try:
        return opener.url_bytes(url)
    except OSError as e:
        raise OSError(f"{type(e).__name__} fetching {url}: {e}") from e


def _pyfiji() -> None:
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))


def pane_fetch() -> int:
    """Download the static default, from the transcription's own idea of what it is.

    The URL comes from `url_opener.DEFAULT_URL` rather than from a string here, so the table
    can only ever describe the file the row would actually ask for.
    """
    _pyfiji()
    from pyfiji.ij1 import url_opener

    url = url_opener.DEFAULT_URL
    URLS.mkdir(parents=True, exist_ok=True)
    data = fetch(url)
    name = url[url.rfind("/") + 1:]
    (URLS / name).write_bytes(data)
    rows = [{"what": STATIC_DEFAULT, "url": url, "file": name,
             "bytes": str(len(data)), "sha256": hashlib.sha256(data).hexdigest()}]
    lines = ["\t".join(COLUMNS)]
    lines += ["\t".join(r[c] for c in COLUMNS) for r in rows]
    DIGESTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"fetched {name}: {len(data)} bytes -> {DIGESTS.name}")
    return 0


def findings(rows: list[dict[str, str]] | None = None,
             specimens_dir: pathlib.Path | None = None,
             default_url: str | None = None) -> list[str]:
    """Every complaint `--check` has, each tagged; populations injectable for tests.

    `digest:` the specimen bytes are not the row's; `url:` `URLOpener`'s static default
    has moved off the URL the row records. Defaults are the committed table, `build/urls`
    and `url_opener.DEFAULT_URL`.
    """
    if default_url is None:
        _pyfiji()
        from pyfiji.ij1 import url_opener

        default_url = url_opener.DEFAULT_URL
    if rows is None:
        rows = [row()]
    if specimens_dir is None:
        specimens_dir = URLS
    bad: list[str] = []
    for r in rows:
        why = matches(specimens_dir / r["file"], r)
        if why is not None:
            bad.append(f"digest: {r['file']}: {why} — run "
                       f"`python {pathlib.Path(__file__).name} --fetch`")
        if default_url != r["url"]:
            bad.append(f"url: {STATIC_DEFAULT} is {default_url}, table says {r['url']}")
    return bad


def pane_check() -> int:
    """Offline. The bytes are the table's, and the table's URL is still the row's.

    Two questions, and the second is the one a digest cannot ask: a table that agrees with
    `build/urls` says nothing if `URLOpener`'s static default has since moved to another
    file. So the URL is compared against `url_opener.DEFAULT_URL` as well.

    **`DEFAULT_URL` and not `_url`.** The field is process-wide and a dialog rewrites it, so
    comparing against it would make this pane's answer depend on whether anything had typed
    a URL first — a check tool that can be made to fail by using the application is not a
    check. The constant is what a fresh session offers.
    """
    r = row()
    found = findings([r])
    digest = [f for f in found if f.startswith("digest: ")]
    drift = [f for f in found if f.startswith("url: ")]
    if not digest:
        print(f"OK    {r['file']}: {r['bytes']} bytes, digest matches")
    for f in digest:
        print(f"FAIL  {f[len('digest: '):]}")
    if not drift:
        print(f"OK    {STATIC_DEFAULT} is still {r['url']}")
    for f in drift:
        print(f"FAIL  {f[len('url: '):]}")
    # **This NOTE is not a declined comparison, and there is no `DECLINES` here on purpose**
    # ([#228](https://github.com/aseeber/PyFiji/issues/228)). That ticket read it as one of
    # three checks that exit 0 while skipping a comparison; measured, the other two name a flag
    # that would restore theirs and this one names an absence nothing restores -- no copy of
    # these bytes exists to diff against, so there is no argument to pass. What corroborates
    # them is the paragraph above, and it is stronger. A `DECLINES` entry here would put a
    # standing caveat into a census whose only value is that it is short and actionable.
    for what in ("WHAT AGREED WITH THIS TABLE", "independent copy"):
        print(f"NOTE  {what}: {env(what)}")
    return 1 if found else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="download the static default and rewrite the digest table")
    parser.add_argument("--check", action="store_true",
                        help="verify build/urls against the committed table, offline")
    args = parser.parse_args(argv)
    if args.fetch:
        return pane_fetch()
    if args.check:
        return pane_check()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
