# Every key in the team's IJ_Prefs.txt, and whether it can change PyFiji

196 keys, from `C:\Users\Andrew\.imagej\IJ_Prefs.txt` at ImageJ 1.54p. Regenerate with
`python tools/prefs_audit.py --doc`; the decision this feeds is
[ADR 0011](../adr/0011-preferences.md) and the *effect* of the same file on a
running Fiji is measured separately in [`prefs-reference.txt`](prefs-reference.txt).

**The audit's answer in one line: of 196 keys, 10 hold a value the team chose rather than ij1's default**, and every
one of those belongs either to the shortcut mechanism or to a command PyFiji has
not built. Nothing in the file reaches milestone 1.

| category | keys | what it can change |
| --- | --- | --- |
| recent-commands | 101 | Fiji's own `Recent_Commands` list; [#15](https://github.com/aseeber/PyFiji/issues/15)'s |
| behaviour | 34 | a setting a command reads |
| bio-formats | 24 | nothing: no JVM, so no `loci.plugins` |
| recent-files | 15 | `File ▸ Open Recent`'s rows |
| geometry | 13 | where a window opens |
| hotkey | 4 | **menu rows and accelerators** |
| last-path | 3 | which folder or file a dialog starts at |
| bitfield | 2 | 46 packed bits, 11 of them inert |

## The keys whose value is the team's, not ij1's

| key | value | ij1's default | read at |
| --- | --- | --- | --- |
| `.resizer.zero` | `true` | `false` | CanvasResizer.java:14, per instance |
| `.zproject.method` | `1` | `0` | ZProjector.java:27, per instance; AVG |
| `ap.options` | `264257` | `64` | ParticleAnalyzer.java:98, CLEAR_WORKSHEET |
| `fps` | `60.0` | `7.0` | Animator.java:12 |
| `plugin00` | `h,"*Z Project...[u]",ij.plugin.Hotkeys("Z Project...")` | — | Menus.java:603 installPlugins, at startup |
| `plugin01` | `h,"*Tile[J]",ij.plugin.Hotkeys("Tile")` | — | Menus.java:603 installPlugins, at startup |
| `plugin02` | `h,"*PNG...[0]",ij.plugin.Hotkeys("PNG...")` | — | Menus.java:603 installPlugins, at startup |
| `plugin03` | `h,"*recent commands[9]",fiji.util.Recent_Commands` | — | Menus.java:603 installPlugins, at startup |
| `pp.options` | `0` | `1` | PlotWindow.java:106, SAVE_X_VALUES |
| `prefs.options` | `549601296` | `549457938` | Prefs.java:554 loadOptions |

`prefs.options` is on that list and should not be read as configuration:
its four differing bits are all ones `loadOptions` does not read, and
`549457938 - (1<<1) - (1<<12) + (1<<14) + (1<<17)` is exactly `549601296`.
The team's value *is* ij1's default put through one save. See
`ij1/prefs.py`'s `Bit.loaded`.

## Every key

| key | value | category | at ij1's default? | read at |
| --- | --- | --- | --- | --- |
| `.Control_Panel.@Main` | `1212 247 136 402` | geometry | n/a | ControlPanel, 'x y w h' in one value |
| `.avi.reader.path` | `<path, redacted>` | last-path | n/a | AVI_Reader |
| `.b&c.loc` | `1192,262` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.bioformats.autoscale` | `true` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.colorMode` | `Default` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.concatenate` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.crop` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.firstTime` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.groupFiles` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.mustGroup` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.openAllSeries` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.roiMode` | `ROI manager` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.showMetadata` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.showOMEXML` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.showROIs` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.specifyRanges` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.splitFocalPlanes` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.splitTimepoints` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.splitWindows` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.stackFormat` | `Hyperstack` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.stackOrder` | `XYCZT` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.stitchTiles` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.swapDimensions` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.ungroupFiles` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.upgradeCheck` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.virtual` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.bioformats.windowless` | `false` | bio-formats | n/a | loci.plugins — out of scope, no JVM |
| `.debug.loc` | `289,147` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.import.sequence.dir` | `<path, redacted>` | last-path | n/a | FolderOpener |
| `.log.height` | `250` | geometry | n/a | TextWindow / TextPanel |
| `.log.loc` | `158,96` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.log.width` | `400` | geometry | n/a | TextWindow / TextPanel |
| `.manager.loc` | `793,443` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.recent.command.lastIndex` | `4` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command0` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command1` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command10` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command11` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command12` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command13` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command14` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command15` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command16` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command17` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command18` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command19` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command2` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command20` | `Quit` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command21` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command22` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command23` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command24` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command25` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command26` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command27` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command28` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command29` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command3` | `Quit` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command30` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command31` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command32` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command33` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command34` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command35` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command36` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command37` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command38` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command39` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command4` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command40` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command41` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command42` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command43` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command44` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command45` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command46` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command47` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command48` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command49` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command5` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command50` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command51` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command52` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command53` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command54` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command55` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command56` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command57` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command58` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command59` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command6` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command60` | `Out [-]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command61` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command62` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command63` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command64` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command65` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command66` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command67` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command68` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command69` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command7` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command70` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command71` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command72` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command73` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command74` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command75` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command76` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command77` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command78` | `Quit` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command79` | `Brightness/Contrast...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command8` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command80` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command81` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command82` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command83` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command84` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command85` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command86` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command87` | `Channels Tool...` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command88` | `Red` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command89` | `Green` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command9` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command90` | `Make Composite` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command91` | `16-bit` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command92` | `Red` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command93` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command94` | `Close` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command95` | `Quit` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command96` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command97` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command98` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.recent.command99` | `In [+]` | recent-commands | n/a | fiji.util.Recent_Commands (Fiji) |
| `.resizer.zero` | `true` | behaviour | **no** | CanvasResizer.java:14, per instance |
| `.results.height` | `751` | geometry | n/a | TextWindow / TextPanel |
| `.results.loc` | `22,425` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.results.width` | `1323` | geometry | n/a | TextWindow / TextPanel |
| `.threshold.dark` | `true` | behaviour | yes | ThresholdAdjuster.java:211 — default IS blackBackground, itself a pref |
| `.threshold.loc` | `-654,126` | geometry | n/a | Prefs.getLocation, Prefs.java:645-670 |
| `.threshold.mode` | `0` | behaviour | yes | ThresholdAdjuster.java:97, RED |
| `.threshold.no-reset` | `true` | behaviour | yes | ThresholdAdjuster.java:220 |
| `.threshold.raw` | `false` | behaviour | yes | ThresholdAdjuster.java:229 |
| `.zproject.method` | `1` | behaviour | **no** | ZProjector.java:27, per instance; AVG |
| `ap.options` | `264257` | behaviour | **no** | ParticleAnalyzer.java:98, CLEAR_WORKSHEET |
| `bcolor` | `#000000` | behaviour | yes | Toolbar.java:103 static init |
| `dir.image` | `<path, redacted>` | last-path | n/a | OpenDialog.getDefaultDirectory |
| `div-by-zero` | `Infinity` | behaviour | yes | FloatBlitter.java:15 |
| `fcolor` | `#FFFFFF` | behaviour | yes | Toolbar.java:102 static init |
| `fps` | `60.0` | behaviour | **no** | Animator.java:12 |
| `ij.x` | `1552` | geometry | n/a | ImageJ.java:106, saved at :721-722 |
| `ij.y` | `0` | geometry | n/a | ImageJ.java:106, saved at :721-722 |
| `jpeg` | `85` | behaviour | yes | FileSaver.java:24, DEFAULT_JPEG_QUALITY |
| `measurements` | `19` | behaviour | yes | Analyzer.java:40, AREA+MEAN+MIN_MAX |
| `menu.size` | `15` | behaviour | yes | Menus.java:93; Menus.java:80 is 15 on Windows |
| `new.fill` | `1` | behaviour | yes | NewImage.java:30, FILL_BLACK |
| `new.height` | `512` | behaviour | yes | NewImage.java:27 static init |
| `new.slices` | `1` | behaviour | yes | NewImage.java:28 static init |
| `new.type` | `0` | behaviour | yes | NewImage.java:29, GRAY8 |
| `new.width` | `512` | behaviour | yes | NewImage.java:26 static init |
| `noise.sd` | `25.0` | behaviour | yes | Filters.java:11 |
| `plugin00` | `h,"*Z Project...[u]",ij.plugin.Hotkeys("Z Project...")` | hotkey | n/a | Menus.java:603 installPlugins, at startup |
| `plugin01` | `h,"*Tile[J]",ij.plugin.Hotkeys("Tile")` | hotkey | n/a | Menus.java:603 installPlugins, at startup |
| `plugin02` | `h,"*PNG...[0]",ij.plugin.Hotkeys("PNG...")` | hotkey | n/a | Menus.java:603 installPlugins, at startup |
| `plugin03` | `h,"*recent commands[9]",fiji.util.Recent_Commands` | hotkey | n/a | Menus.java:603 installPlugins, at startup |
| `pp.fontsize` | `14` | behaviour | yes | PlotWindow.java:52; FONT_SIZE is :26 |
| `pp.height` | `340` | behaviour | yes | PlotWindow.java:109; HEIGHT is :25 |
| `pp.options` | `0` | behaviour | **no** | PlotWindow.java:106, SAVE_X_VALUES |
| `pp.width` | `600` | behaviour | yes | PlotWindow.java:108; WIDTH is :24 |
| `precision` | `3` | behaviour | yes | Analyzer.java:42 static init |
| `prefs.options` | `549601296` | bitfield | **no** | Prefs.java:554 loadOptions |
| `prefs.options2` | `2` | bitfield | yes | Prefs.java:585 loadOptions |
| `raw.gap` | `0` | behaviour | yes | ImportDialog.java:37 static init |
| `raw.height` | `512` | behaviour | yes | ImportDialog.java:34 static init |
| `raw.n` | `1` | behaviour | yes | ImportDialog.java:36 static init |
| `raw.offset` | `0` | behaviour | yes | ImportDialog.java:35 static init |
| `raw.options` | `0` | behaviour | yes | ImportDialog.java:59 static init |
| `raw.type` | `0` | behaviour | yes | ImportDialog.java:32 static init |
| `raw.width` | `512` | behaviour | yes | ImportDialog.java:33 static init |
| `recent00` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent01` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent02` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent03` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent04` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent05` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent06` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent07` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent08` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent09` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent10` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent11` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent12` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent13` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `recent14` | `<path, redacted>` | recent-files | n/a | Menus.java:1700, File > Open Recent |
| `roicolor` | `#FFFF00` | behaviour | yes | Roi.java:71 static init |
| `showcolor` | `#00FFFF` | behaviour | yes | ImageCanvas.java:50 static init |
