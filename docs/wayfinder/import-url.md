# `File ▸ Import ▸ URL...`: the dialog arm, and the one cold cell

Findings from [#56](https://github.com/aseeber/PyFiji/issues/56). `URLOpener` has two
halves and #49/#50/#52/#55/#57/#60 built one of them; this is the other — a
`GenericDialog`, a five-way dispatch on what was typed, and the only row in #43's whole
effect reference that opens a socket.

Nothing here needed a Fiji launch. The one thing it needed from the network is one 49.9 KiB
GIF, fetched once by `tools/url_open_survey.py --fetch` and pinned by
`import-url-digests.tsv`.

## 1. The ticket's blocking edge was stale, and the reason is a third door

#56 was filed blocked on [#53](https://github.com/aseeber/PyFiji/issues/53), on the ground
that its one measured cell is a GIF and so *"needs the GIF decoder"*. It did not. ij1 has
**three** ways into a GIF and only one reaches the reader nobody here has read:

| door | dispatch | reader |
| --- | --- | --- |
| `File ▸ Open Samples`, warm cache | `openCachedImage:536-537` | `openJpegOrGif` → `Toolkit` |
| `File ▸ Import ▸ URL...` | `openURL:460-461` | `openJpegOrGifUsingURL` → `Toolkit` |
| `File ▸ Open...` | `getFileType`'s `case GIF`, `:355-356` | **`ij.plugin.GIF_Reader`** |

The first two go through `Toolkit.createImage`, which `ij1/awt_image.py` has stood in for
since #57 — so the cell was reproducible the day that ticket landed, and the two digests
that were supposed to be blocked (`img.px=f4413661`, `img.lut=256:fbb5900f`) matched on the
first attempt. `GIF_Reader`'s 741 lines are still unread, and still only `File ▸ Open...`
wants them.

The lesson is the one #51 recorded about deriving a row's dispatch from its extension: the
extension names a *format*, and what decides the reader is the **door**. Three doors, one
format, two answers.

## 2. `openJpegOrGifUsingURL` is two lines where `openJpegOrGif` is forty

This is the finding the measured cell is made of. `Opener.java:668-677`:

```java
Image img = Toolkit.getDefaultToolkit().createImage(url);
if (img!=null) { ImagePlus imp = new ImagePlus(title, img); return imp; }
else return null;
```

Against `openJpegOrGif` (`:698-746`), four things are missing:

| `openJpegOrGif` | here |
| --- | --- |
| the CMYK catch (`:703-707`) | nothing; a bad decode is `openURL`'s catch |
| `convertGrayJpegTo8Bits` (`:708-709`) | **not called** |
| `fi.directory` / `fileName` / `fileFormat` (`:710-714`) | **no `FileInfo` at all** |
| the EXIF rotation (`:716-745`) | **not applied** |

**The third is what `img.fi=Untitled|<url>` is.** With no reader-supplied `FileInfo`, the
`ImagePlus` `URLOpener` builds gets one from the **lazy** branch of
`getOriginalFileInfo` (`ImagePlus.java:2461-2469`), which sets `url` and `directory` and
leaves the name alone — so the name is `FileInfo`'s own constructor default,
`"Untitled"` (`FileInfo.java:160`). PyFiji's `FileInfo.file_name` defaulted to `None`,
which would have rendered `-|<url>`; every reader overwrites it, so the difference was
invisible until a path arrived that fills no `FileInfo` at all.

**And the second is a divergence inside ij1.** A grey JPEG collapses to 8-bit through
`File ▸ Open Samples` and stays 24-bit RGB through this row — missing *twice*, at
`URLOpener:38-39` and again at `Opener.java:708-709`, so a reader who patched one site
would still be right. `Dot Blot` is the specimen and both halves are asserted.

## 3. `URLOpener:99-102` is dead on one arm and live on the other

`:99` guards on the URL being absent or empty:

```java
if (fi!=null && (fi.url==null || fi.url.length()==0)) { fi.url = url; imp.setFileInfo(fi); }
```

On the **GIF/JPEG** arm it cannot fire. The outer `ImagePlus(String)` set its own `url`
field (`ImagePlus.java:154-155` — guaranteed, because the prefixing at `:73-74` puts `://`
in front of anything without it), so by the time `:88` asks, the lazy branch has already
put the URL there and the or-empty test is false.

On the **`.tif`** arm it is the live one. `openTiff(InputStream, name)` supplies a real
`FileInfo` whose `url` is the **empty string** (`TiffDecoder.java:90`), so `fileInfo` is
not null, the lazy branch is skipped, and `:100` is what fills it.

Same four lines, two paths, exactly one reachable branch each. That is why they are
transcribed rather than assumed inert, and both directions are asserted.

## 4. `noExtension`'s length rule counts the dot

`URLOpener.java:112-122` answers *"is this a web page?"*, and `(url.length()-lastDot)>6`
is the clause a reading gets wrong. It counts the dot **and** everything after it, so the
boundary is `.xxxxx`:

| extension | characters from the dot | verdict |
| --- | --- | --- |
| `.tiff` | 5 | an extension |
| `.tiffx` | **6** | an extension — the boundary |
| `.tiffxy` | 7 | a **web page** |

So `…/thing.tiffff` opens a browser. Swept across 1–8 characters rather than asserted at
one point, because a `>=6` mutation agrees everywhere except at exactly six — and `.jpeg?`
and `.html#`, the two strings the clauses either side of it test, are both six.

Two more: `lastSlash` is reset from -1 to **0** (`:116`) so a relative string with no slash
compares against 0, and the early return at `:113-114` exempts `.jpg?`, `.jpeg?` and
`.png?` — a thumbnail URL whose last dot is inside the query string would otherwise be
called extensionless.

## 5. `.gif?` is missing from two lists, and the first one hides the second

`Opener.openURL:460` exempts `.jpg?` and `.jpeg?` and not `.gif?`, which reads as a
reachable defect: a GIF with a query string should fall past the JPEG/GIF arm to the
content-type sniff.

From **this row** it is unreachable. `noExtension` has the same gap, and its length clause
sees `.gif?w=1` as eight characters — so `URLOpener` sends the URL to a **browser** before
`openURL` is ever called. The omission is real and shows through `IJ.openImage(url)`, which
enters `openURL` directly. Both halves are asserted, including the fact that the row cannot
show it.

## 6. `openCachedImage` keys on the last path segment and ignores the host

`:532-533` is `new File(ijDir+"samples", url.substring(slash+1))`. Scheme, host and every
directory above the file are discarded, so *any* URL ending in a cached sample's name is
served from disk.

Found the hard way: a test that fetched `http://example.com/flybrain.zip` got the cached
`flybrain.zip` and never reached the socket. It is ij1's behaviour, it has its own
assertion now, and it is a trap for every test that needs the cold path — which is why the
`.tif` comparison in §7 uses a URL whose last segment misses on purpose.

## 7. The cold `.tif` arm has a second door, and it needed no new evidence

Nothing measured opens a `.tif` by URL, so that arm has no cell. But **the same bytes have
one through `File ▸ Open Samples`** — `Tracks for TrackMate (807K)` is `FakeTracks.tif` —
and the two paths must agree on every key except the ones the cache supplies.

They do, on **18 of the cell's 22 keys**, and the four that differ are the title, the two
window lists and `img.fi`:

```
warm   <fiji>/samples/FakeTracks.tif|http://fiji.sc/samples/FakeTracks.tif
cold   FakeTracks2.tif|http://fiji.sc/samples/FakeTracks2.tif
```

`openTiff`'s stream constructor names the file and leaves the directory empty; `:100` fills
the URL either way. That turns a branch with no reference into a branch checked against
Fiji's, which is better than any self-consistency test could have been.

## 8. The static `url` is written before the trim

`:71-72` is two assignments to the same identifier and they are not the same variable:

```java
url = gd.getNextString();   // the static field
url = url.trim();           // the local, which shadows it inside run()
```

So a session remembers **exactly what was typed**, spaces and all, and dispatches on the
trimmed copy. A transcription that trimmed first would be invisible on every URL without
spaces, which is most of them.

The field is also what makes the measured cell the cell it is: the dismisser supplied no
`url=`, so `getNextString` returned the initialiser at `:18`.

## 9. Two roots on one host

`IJ.URL2` is `http://imagej.net/ij` (`IJ.java:48`), so the static default resolves under
`/ij/images/` while the `images.location` preference every sample name resolves through is
`http://imagej.net/images/` (`IJ_Props.txt:437`). The submenu exercises only the second.

That is the whole reason there *is* a cold cell: `clown.gif` is not one of the 36 cached
samples — the menu's `Clown` row is `clown.jpg`, and the cached GIFs are `blobs`, `boats`,
`gel` and `particles` — so `openCachedImage` missed and the fetch ran. `clown.jpg`'s own
cell is the control: same picture, different pixels.

## 10. Three smaller things, each a line that looks tidier wrong

* **The status line is cleared inside the `try`** (`:477`), not in a `finally`. A failed
  fetch therefore leaves the URL in the status bar, because ij1 never reaches that line.
  The first version here used `finally` and would have cleaned up after a failure ij1
  leaves on screen.
* **The catch must not swallow a refusal.** `:479` catches `Exception`; PyFiji re-raises
  `NotTranscribed` first, because a gap in this repo reaching ij1's *"Open URL"* dialog
  would report PyFiji's own absence as the file's fault. A declared divergence with
  nothing to hide behind it: ij1 has no gaps for this to conceal.
* **The case fold is on a copy** (`:454`). `lurl` is only ever tested; `name` came from the
  unfolded URL at `:449`, so `…/CLOWN.GIF` dispatches as a GIF and is titled `CLOWN.GIF`.

`getUrlName` (`:489-510`) has three of its own: `String origUrl = url` at `:490` is
assigned and never read; `.jpg?` and `.png?` share one `+4` offset because both extensions
are four characters, and the second `lastIndexOf` only runs when the first found nothing; a
backslash is tried after a forward slash (`:503-504`), which is how a Windows path handed
to `new ImagePlus(String)` still gets a name.

## 11. What the evidence is, and what it is not

**The bytes.** A digest table written from the bytes it certifies has agreed with nothing,
and this one has no independent *copy* to diff against: the ij1 source distribution ships
`about.jpg` and `microscope.gif`, the jar ships no images, and the install's `samples/`
holds `clown.jpg`, a different file. `import-url-digests-env.tsv` says so in the row
`independent copy`.

What corroborates them is better than a second copy: **a running Fiji decoded its own
download of this URL and recorded the result**, and decoding these bytes reproduces both
`img.px` and `img.lut` exactly. The witness is Fiji's own pixels, which is the thing the
bytes are wanted for.

**The fetch.** `tests/conftest.py`'s `served_urls` substitutes `opener.url_bytes`, so
**every cell asserted through it is silent about the network** — the `%20` escaping, a
redirect, a content encoding, the `IJ.error` a failed request produces. That is CONTEXT.md's
thirty-fifth caution and the naming lives at the installation, as the caution requires. What
covers the fetch instead is the `fetched_url` fixture, which performs the real request
whenever `build/urls` is cold or stale and certifies the result against the committed
digest.

Why substitute at all: the URL string is part of what is asserted. `img.fi` records it, so
a test cannot point the row at `http://localhost:…` and still compare against Fiji's cell.

**Four of the five arms have no cell.** Nothing measured launches a browser, opens an
`Editor` or installs a jar, so the dispatch is evidenced from ij1's source — 17 URLs, one
per arm-selecting clause — and each unbuilt arm refuses by name. That is thin for
*behaviour* and sufficient for *selection*, which is the only thing a refusal can be wrong
about.

**The mutation sweep: 45 of 46 caught, over two passes.** Six survivors on the first pass,
and every one was a test gap rather than a dead rule:

| survivor | why it survived | what fixed it |
| --- | --- | --- |
| `lastDot<lastSlash` deleted | `…/v1.2/page` is 7 characters from its dot, so the *length* rule caught it anyway | `http://x/a.b/cd`, 5 characters |
| the static default moved to the samples' root | the test fixture sets `_url` before every test, so it was asserting the fixture | a `DEFAULT_URL` constant the fixture cannot move |
| the grey-JPEG collapse put back into `open_url_image` | the test drove the *reader*, and the omission is at two layers | assert through the arm as well |
| `.png?` looked for unconditionally | `…/a.png?b.jpg?c` gives the same answer either way | `…/a.jpg?b.png?c`, where the order discriminates |
| the success-path status clear deleted | only the *failure* case was covered, and it never reaches that line | assert `IJ.statuses == [url, ""]` |
| the cache hit stopped short-circuiting | the patch text did not match | corrected — then **71 tests failed**, because all 36 sample rows rest on it |

**Two survive every pass, and both are recorded as expected rather than fixed.**

`lastSlash`'s reset from -1 to 0 is **inert by proof**: for a string with no slash, `lastDot`
is either -1 (the first clause has already returned) or `>= 0`, and `0 <= lastDot` is neither
`< -1` nor `< 0`. Kept because it is ij1's line, with the proof in the docstring.

The `fi`-fetch's **position** is the second, and it arrived from code review. ij1 captures
the `FileInfo` at `:41`/`:88` — *before* the `CompositeImage` gate — and reuses that object
through the gate and the fill; this fetched it afterwards, which asks the *wrapped* image
instead. Corrected in both arms, all 1929 tests still pass, and a specimen was built to try
to separate the two orders (`FluorescentCells.tif`'s bytes served at a `.tif` URL, the only
way to reach the gate and the fill on one image) — it did not separate them. So the
correction is right by ADR 0005 and invisible to the suite, which is what "expected
survivor" means here.

Keeping both in the sweep is the point: a future change that made either observable shows up
as a mutant that *started* being caught.

## 13. What code review moved, beyond the two above

Two reviewers ran against the fixed point. Neither axis found the row wrong; both found the
*evidence* thinner than it read.

* **Eight wrong line citations**, verified one at a time against the pinned tree:
  `ScrollbarWithLabel:173` is `Color.white` and darkGray is at **:202**; `this.url=pathOrURL`
  is `ImagePlus.java:154-155`; `createImage`/`new ImagePlus` are `Opener.java:671`/**:673**;
  `openZipUsingUrl` ends at **:616** and `openDicomStack` begins at **:618**;
  `openUsingImageIO`'s white composite is **:762-771** and its `FileInfo` **:775-781**;
  `addStringField`'s `columns<=8` rule is **:302**; and the `CompositeImage` gate is
  `:42-51`/`:89-98`, not `:41-51`/`:88-98` — `:41` and `:88` are the `FileInfo` fetch, cited
  on their own line. Two of those were **pre-existing** errors this ticket would have
  propagated. Fourth ticket running where a citation was the defect class.
* **Three row numbers, all wrong, and none the same as the others.** `URL...` is **line 55**
  of `command-effects.tsv` and the `File ▸ Open Samples` rows are **lines 11-47** — so the
  counter-example is eight lines past the last of them, not "three rows below" and not
  "fourteen". The thirty-sixth caution's own advice is to make such a claim falsifiable by
  opening a file, and the first version of it was not.
* **§6 asserted wording, not prevention** — which is the *other* half of the thirty-sixth
  caution, unfollowed by the diff that added it. It now asserts that a refusing arm opened no
  image, showed no window and reached no socket.
* **The repair fetch was a byte-identical copy of `opener.url_bytes`**, so the thirty-fifth
  caution's remedy — drive the real layer once — was not actually in place: the socket was
  certified by its own duplicate. `url_open_survey.fetch` now calls the transcription.
* **`awt_image.read` grew a `raw` parameter with no caller** (its only prospective one
  refuses), and `folder_opener.DARK_GRAY` became a re-export justified by importers that do
  not exist. Both deleted.
* **`strip()` is not `trim()`.** Java trims characters `<= U+0020`; Python's `strip()` removes
  every Unicode whitespace character. A URL pasted with a no-break space would have been
  silently repaired here and not by ij1 — reachable, since the argument is whatever a user
  pasted. `java_trim` now does Java's, and the test covers **both** directions, because
  `U+001F` goes the other way: Java trims it and Python does not.

## 12. What this leaves open

* **`openZipUsingUrl`** (`:600-616`) reads a `ZipInputStream` in **archive** order and has
  an arm for a multi-entry DICOM stack (`openDicomStack`, `:618-666`). `open_zip` is a path
  reader in central-directory order and is not the same function — reusing it would look
  right. Refused by name.
* **The DICOM arm** (`:462-464`) hands a URL to a plugin `dicom.DICOM` reads paths for, and
  then tests `getWidth()==0` to turn a failed decode into null — a second outcome nothing
  here produces.
* **`openPngUsingURL`** (`:679-696`) is `ImageIO.read` with **none** of
  `openUsingImageIO`'s postlude: no white composite over a transparent entry (`:762-771`), no
  `FileInfo` (`:775-781`).
  So an indexed PNG's pixels here differ from the same file through `File ▸ Open...`, and
  reusing the composite would be right for one door and wrong for this one.
* **The content-type sniff and `HandleExtraFileTypes`** (`:467-475`), reachable for `.tiff`
  and for a GIF with a query string.
* **`BrowserLauncher`, `Editor` and `IJ.open` on a jar** — three arms, three windows PyFiji
  does not have. `openTextFile`'s macro-install half (`:124-150`) is the fourth argument and
  still waits on an interpreter.
* **`IJ.register`** (`:105`) is not transcribed: its whole purpose is ij1's own comment,
  *"keeps this class from being GC'd"*, and a Python module already holds the class for the
  process's life.
