# What the port cost, and the three substitutions it took

[#138](https://github.com/aseeber/PyFiji/issues/138) is the ticket, and it closes
[map #77](https://github.com/aseeber/PyFiji/issues/77): *"a third-party Python plugin PyFiji
loads, proven by smFRETanalyzer, with its outputs compared against the Java plugin's."* The
comparison is committed — [`smfret-verdict.tsv`](smfret-verdict.tsv) is the bar and
[`smfret-smoke.tsv`](smfret-smoke.tsv) is the witness, and [`the-bar.md`](the-bar.md) is why
there are two. This document is the third deliverable: **the named divergences**, which was the
map's own rule for the fallback — *"where no ij1 mechanism exists, the fallback is recorded as a
named divergence"*.

The port itself is committed nowhere. It lives in a plugin directory behind
`PYFIJI_FIXTURE_DIR`, per [ADR 0020](../adr/0020-python-plugin-contract.md)'s #98 addendum §1,
and nothing in this repository imports it. What is committed is
[`tools/smfret_port_run.py`](../../tools/smfret_port_run.py), which names menu labels and never a
class, and the two tables the round writes.

## 1. The list, and the finding is what is *not* on it

Three substitutions, in three functions, and **not one of them stands in for an ij1 mechanism.**

| what was substituted | for | where | measured against |
| --- | --- | --- | --- |
| `cv2.findTransformECC(MOTION_AFFINE)` | **TurboReg**'s affine fit | `channel_mapper.affine_from_planes` | [`affine-fit-python.tsv`](affine-fit-python.tsv)'s `fit` group — 11 of 199 spots cross an `(int)`, which clears the 188 bar of [the-bar.md §2](the-bar.md) exactly |
| `scipy.ndimage.map_coordinates(order=3, mode="reflect")` | **TurboReg**'s cubic-spline resample | `channel_mapper.resample_source` | the same file's `warp` group — 3.9e-06 counts of float difference, 0 mask pixels of 131 072 disagreeing, **0** pixels differing after `convertToShort(false)` |
| `h5py` | **JHDF5**'s writer | `analyzer.write_h5` | [`hdf5-writer.tsv`](hdf5-writer.tsv), taken with JHDF5 itself — four dataset properties are h5py *defaults away* from wrong, and the fifth is a deliberate divergence |

**The map's rule anticipated ij1 fallbacks and the port took none.** TurboReg and JHDF5 are jars
Fiji ships and ij1 does not contain, so no mechanism was bypassed — there was none to bypass. The
same three lines would be needed by a plugin written against ij1 in Java, which is the sense in
which they are the plugin's dependencies and not the port's shortcuts.

**`numpy` is on none of the rows and that is not an omission.** A PyFiji plane *is* a `numpy`
array ([`CONTEXT.md`](../../CONTEXT.md)'s Plane entry) and `numpy` is a declared PyFiji
dependency, so `np.asarray(ip.pixels)` reaches PyFiji's own representation rather than going
around it. `CONTEXT.md`'s mechanism test is the rule: *"is there a behaviour with a quirk somebody
can check? If yes it is a mechanism and PyFiji builds it; if no, the caller writes numpy."* Every
vectorised loop in the port is on the second side of that line — `neighborhoodMaskToBackgroundMask`
is `> 0` over a plane, and Java's own version is safe only because each pixel is read before it is
written, which is a property of that loop and not of a method.

The one arguable entry is `np.linalg.solve` in `channel_mapper.transform_from_mapping`, recovering
an affine from three landmark correspondences. It is left off the list because ij1 has no
mechanism there either — and because
[`tools/smfret_reference.py`](../../tools/smfret_reference.py) does the same recovery with
Cramer's rule in plain Python, so the bar a port is judged by needs no library the port used.

### The 18 mechanisms it reached instead

`concatenator`, `file_saver`, `filters3d`, `generic_dialog`, `ij`, `image_calculator`,
`image_converter`, `image_plus`, `image_processor`, `image_stack`, `macro`, `maximum_finder`,
`opener`, `results_table`, `rgb_stack_merge`, `roi`, `type_converter`, `z_projector` — eighteen
`pyfiji.ij1` modules, in 2 220 lines of plugin source. The port's own suite adds `executer` and
`gaussian_blur`.

That number is the map's answer as much as the tables are. Every one of those eighteen was built
by a PyFiji ticket, and the port is the first client of any of them that PyFiji did not write.

## 2. What the port cost, in rows

Two rounds, one specimen (`hel1.tif`, 30 frames, 512×512), 15 outputs each, 23 rows each.

| round | rows | `pass` | licensed reds | agreement |
| --- | --- | --- | --- | --- |
| `--per-stage` — the bar | 23 | 20 | 3 | 23 of 23 |
| end to end — the witness | 23 | 11 | 12 | 23 of 23 |

**The bar's three licensed reds, each a different discriminator.** `the-bar.md` §5 is the
reasoning and `smfret_reference.py`'s `_PER_STAGE_PREDICTIONS` is the code; the point of three
names rather than one `fail` is that a bare `fail` would have thrown two of the three
measurements away.

* `1 / bytes / _mapping_qc_image.tif` → **`display-rescale`**. `display_max` is 52 under
  TurboReg's map and 51 under the port's, and the 8-bit cast scales by `256/(max-min+1)` off that
  extreme — so a 16-bit plane differing on 6% of its area becomes an 8-bit channel differing on
  98.8%. Handed TurboReg's own affine the port reproduces the file byte for byte (#131), so the
  fit is the only free variable.
* `3 / bytes / .h5` → **`not-comparable`**. Canonicalising is length-changing and an `.h5` records
  its own offsets, so no writer reaches the committed digest and #79's directory length is
  redacted (#137).
* `3 / bytes / _fret_source_bg.tif` → **`reference-noise`**. One differing 16-bit voxel of
  3 932 160, at one of the twelve boundary sites the substituted spline's last ULP can reach —
  computed from the specimen and the committed affine alone (#135).

**The witness's twelve are one cause and the two above.** Ten rows are `fit-divergence`: the fit
clears the bar and still crosses 11 of 199 spots, so every byte sampled through it differs, and
one spot fewer survives `smFRETSpotFinder`'s four thresholds — 198 molecules, in a `.traces` 120
bytes shorter. Two rows of the twelve are the bar's own `display-rescale` and `not-comparable`.

**The three rows that make the witness worth committing** are the ones that stayed green on a
count the reference never produced. `.traces body` and `_spotf_spots.csv vs .traces` judge the
port against **itself** — 198 is self-consistent through both files — and
`bytes / _spotf_finding.json` is byte-exact, so stage 2's record of the eight thresholds and five
paths it was handed reproduces the reference's digest while everything downstream of them moved.
That is the seam failure §1 says the per-stage unit cannot catch, tested rather than argued: a
port writing a mapping file the next stage misreads, self-consistently, passes every per-stage
digest and fails these.

## 3. What is not measured

* **One specimen.** Every number here is `hel1.tif`'s. The 188-spot bar is bound to it and says
  so; the twelve boundary sites are computed from it; `display_max = 52` is its own extreme. A
  second microscope's channel map needs the bar re-measured, not re-argued.
* **The `.h5`'s canonical digest, permanently.** Not a deadline that slipped —
  [the-bar.md §6](the-bar.md) records why there is nothing to corroborate it *against*. What
  replaces it is the file's seven datasets, four of which have a second committed record taken
  independently of the `.h5`.
* **The other 199 rows of `run.tsv`'s parameter space.** The round sends the reference run's own
  eighteen values. Nothing here prices a different `spot threshold`, and the tables would not
  notice if a parameter were ignored so long as the reference used the same one.
* **The GUI path.** The round goes through `executer.run` — the synchronous door — because macro
  options are thread-keyed (#101). A human clicking the row is the same code with a worker thread
  in front of it, and no committed evidence covers the click.
* **The port's own suite is not run here and cannot be.** ADR 0020's #98 addendum §1 is one-way:
  the repository may not see the port. The `reference-noise` and `display-rescale` discriminators
  are measured *there* — this repository cites them and does not check them, which is
  [ADR 0015](../adr/0015-evidence-for-another-implementation.md)'s thirty-first caution for the
  fourth time in this effort.

## 4. What expires

* **The two tables**, on the day the port changes. Both are re-derivable in two commands and
  `smfret-verdict-env.tsv` carries the round id and the port's own digest, so a table produced by
  a port nobody has any more at least says which one.
* **`cv2`'s convergence.** The fit clears 188 by exactly nothing. An OpenCV whose ECC converges a
  little differently puts stage 1 under the bar, and the finding then is about how tight 188 is on
  one specimen rather than about the port. `ECC_CRITERIA` is committed in the port and cited in
  `affine-fit-python.tsv`, which is what makes that distinguishable.
* **`h5py`'s defaults.** Three of the four dataset properties agree with JHDF5 *by default*.
  A default that moves in a future h5py moves the `.h5`'s datasets without moving a line of the
  port — and the digest is not the bar, so only the port's own dataset assertions would catch it.
* **The specimen itself.** `hel1.tif` is untracked and local-only. Every row of both tables was
  produced from it, and no checkout has it — which is why the tables are committed evidence and
  the corroboration is re-running the round where the file is.
