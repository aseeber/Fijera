# Both arms build the same dialog, so #82 was never about the dialog

[#82](https://github.com/aseeber/PyFiji/issues/82) asked who builds a Python plugin's
dialog: the **host**, harvesting one from declarations the way SciJava harvests `@Parameter`
annotations without running the command, or the **plugin**, building a `GenericDialog` the
way ij1 plugins do. A prototype built smFRET Spot Finder's 13 parameters both ways against
the real transcribed `ij1/generic_dialog.py`, with `ui/generic_dialog.measurer()` — Qt's
`QFontMetrics`, the measurer #37 established — and nothing shown.

    cell trees equal:   True
    frame sizes equal:  True   (782, 449)  (782, 449)

27 cells, identical, down to every `gridwidth` and column count. The harvester is about
thirty lines and it emits the same `add_*` calls the hand-written arm makes, because there
is nothing else for either of them to call. **So the choice buys nothing on screen**, and
the answer turned on what else a declaration would cost and what the prototype found beside
it. The decision is [ADR 0020](../adr/0020-python-plugin-contract.md)'s #82 addendum: the
plugin builds its own.

Per `/prototype`'s own rule the throwaway script is not committed — this file is the answer
it produced. The parameters are `reference-run.md`'s committed table, not re-read from the
plugin.

## The three things neither arm can express

| | Spot Finder | what is missing |
| --- | --- | --- |
| ~~`File`, `style = "open"`~~ | 2 of 13 (4 of the plugin's 18) | ~~`add_file_field`, a named absence at `generic_dialog.py:109`~~ — **built by [#103](https://github.com/aseeber/PyFiji/issues/103)**, see [`file-field.md`](file-field.md) |
| `min` | 11 of 13 | `GenericDialog` validates nothing past parseability; `invalid_number` has no readers in `src/` |
| author's label | 2 of 13 have one | the other 11 read SciJava's derived wording, not the author's |

The prototype fell back to `add_string_field(label, "", 40)` for the two `File` fields,
which is why its two text fields are 504 px and the frame is 782 wide. A real
`add_file_field` narrows both and adds two `Browse` buttons.

**[#103](https://github.com/aseeber/PyFiji/issues/103) built it, and measured what that
does: `782x449` becomes `413x449`.** 369 px narrower and **exactly as tall**, which the
prediction above did not reach: a file row *is* a string row's height, so those two rows
never contributed any of the 449 in the first place. The client half, `377x352` without the
button row, is now AWT's own number rather than PyFiji's arithmetic — the 13 parameters were
built in Java and packed, `docs/wayfinder/file-field-reference.tsv`'s `spotfinder` case. The
cell count goes 27 → 31: each file row is a `Label` and a `Panel` holding a `TextField` and
a `Browse` button.

**`add_file_field` is the cheap one, and the Qt layer already anticipated it.**
`Cell.browse` is a `(label, mode)` tuple and `ui/generic_dialog._browse` already computes
`"a Folder" if mode == "dir" else "a File"` for the chooser's title (`:313`) — the mode
exists because `addFileField` was foreseen; only `getExistingDirectory` was wired. The
chooser itself is built: [#61](https://github.com/aseeber/PyFiji/issues/61) measured that
Fiji takes `OpenDialog`'s AWT arm, and `ui/open_dialog.py` shows it. A file chooser also
lands on **better** fidelity than the directory field it would sit beside, whose
Qt-against-Swing difference `_browse` declares as a divergence: a file dialog is the
shell's own `#32770` from either toolkit, which is that module's whole fidelity result.

**The eleven derived labels are not merely a convention.** The mapper labels `startSlice`
`Start Slice` explicitly; Spot Finder leaves the same field name unlabelled, so its dialog
reads `Start slice:`. One capital apart, in one plugin, from one author — which is what
"SciJava's convention rather than the author's" means in practice.

## The finding the ticket did not name: six parameters key on `spot`

`_save_label` runs every label through `macro.trim_key`, which cuts at the first space or
colon and lower-cases. Spot Finder's derived labels give:

| parameter | label | macro key |
| --- | --- | --- |
| `inputImageName` | `Image:` | `image` |
| `mappingFile` | `Mapping JSON file:` | `mapping` |
| `startSlice` | `Start slice:` | `start` |
| `endSlice` | `End slice:` | `end` |
| `spotThreshold` | `Spot threshold:` | `spot` |
| `spotTolerance` | `Spot tolerance:` | `spot_0` |
| `spotProminence` | `Spot prominence:` | `spot_1` |
| `spotSigma` | `Spot sigma:` | `spot_2` |
| `cameraBlackLevel` | `Camera black level:` | `camera` |
| `cameraGain` | `Camera gain:` | `camera_0` |
| `spotSpacing` | `Spot spacing:` | `spot_3` |
| `spotMargin` | `Spot margin:` | `spot_4` |
| `edgeMargin` | `Edge margin:` | `edge` |

Thirteen distinct keys, because `_save_label` uniquifies — but **positionally**, so
`spot_3` names whichever `Spot …` field happens to be built eleventh. Reorder the dialog
and the addressable names move.

ij1's own escape hatch costs nothing. Write the labels its documented way and the keys are
the field names, with the **displayed labels byte-identical** — `add_numeric_field` does
`label.replace("_", " ")` for display and `_save_label` keeps the original:

    keys: 'image', 'mapping_json_file', 'start_slice', 'end_slice', 'spot_threshold',
          'spot_tolerance', 'spot_prominence', 'spot_sigma', 'camera_black_level',
          'camera_gain', 'spot_spacing', 'spot_margin', 'edge_margin'
    displayed labels unchanged: ['Image:', 'Mapping JSON file:', 'Start slice:', 'End slice:']

This is the one place the harvesting arm was genuinely stronger: a host deriving labels
could apply the rule mechanically and every key would be the field name by construction,
which is how SciJava addresses parameters. The addendum takes the cheaper half — state the
rule, with this collision as the worked example — because enforcing it means a check PyFiji
invented firing inside a transcribed class, and ADR 0020 §4 puts it out of discovery's
reach regardless: the labels do not exist until the plugin has built its dialog.

## What this does not say

It does not say the dialog is finished. ~~`add_file_field` is filed as
[#103](https://github.com/aseeber/PyFiji/issues/103) and unbuilt, so a port written today
types its four paths by hand.~~ — **#103 is done; a port no longer types its paths, and the
two gaps that remain are `min` and the author's label.** It does not compare against a captured Fiji
dialog — smFRET's dialogs are SciJava's, built by `InputHarvester` and not by
`GenericDialog` at all, so there is no widget-tier reference pixel for them and this
prototype's geometry is PyFiji's own rather than a fidelity claim. And it settles nothing
about what a plugin may import: that a plugin builds its own dialog means it imports
`pyfiji.ij1.generic_dialog`, which is [#102](https://github.com/aseeber/PyFiji/issues/102).
