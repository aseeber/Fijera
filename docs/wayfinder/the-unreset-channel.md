# The channel the harness cannot reset

[#178](https://github.com/aseeber/PyFiji/issues/178) asked what the harness owes a channel it
cannot reset. The answer is a **reader**, and the evidence was already committed. No launch was
taken for any of it.

```bash
.venv/Scripts/python.exe tools/unreset_channel.py --check
```

## 1. The channel, and why a reset was never going to work

`reset()` clears ij1's *internal* clipboard and cannot clear Windows'. So `Edit ▸ Copy to System`
writes a channel that `File ▸ New ▸ System Clipboard` reads back, and neither the harness nor the
JVM boundary stands between them. [#156](https://github.com/aseeber/PyFiji/issues/156) put the
obvious remedy — set a known value — to the human, who refused it: that destroys whatever the
operator had copied, every run, on the one Windows desktop. `run_order_tiers.py` then wrote the
next remedy down as its FIX: *normalise the channels you cannot clear, and pay for a re-take.*

**That prescription is refuted, and the refutation is what four launches did to one key.** A
normalisation is a value you establish and then rely on; this channel does not hold still:

| launch | inherited at row 1 | foreign writes | races | ownership flips |
| --- | --- | --- | --- | --- |
| run 1, a | `text:df8a414f` | 0 | 0 | 0 |
| run 1, b | `image:16x16:3cbc0a77` | 0 | 0 | 1 |
| committed, a | `text:404dd7b1` | 0 | 1 | 0 |
| committed, b | `image:16x16:3cbc0a77` | 2 | 0 | 0 |

Four launches of one design, four different desktops, and **both b launches inherited the a
launch's 16×16 crop before running a command** — the contamination reproduced rather than seen
once. A value established at launch start does not survive to row 32, let alone to row 192.

Three events in the committed pair belong to no row's arm:

| | row | what happened |
| --- | --- | --- |
| half a | 65 `Home` | the read threw `IllegalStateException` |
| half b | 32 `Neuron (5 channels)` | the image was replaced with text |
| half b | 192 `Start Animation [\]` | the image was replaced with different text |

None of those three classes holds a clipboard door — derived from `outside_jvm.EXIT_SITES`, not
listed — and ij1's nine `setContents` sites are all behind a window's own Copy action or a macro
function. The `IllegalStateException` is the load-bearing one: a read of a clipboard **this** JVM
owns never opens the native one, so a lock means a foreign process had it open.

## 2. The witness lied on half its readings, and the next launch proved it

`ij.plugin.Clipboard` is itself the `Transferable` it publishes, and `getTransferData`
(`Clipboard.java:157-173`) renders **lazily** from the `ImagePlus` that was current when
`copyToSystem` ran. `reset()` closes every image; `ImagePlus.flush()` nulls the processor;
`getImage()` then returns null. So one row after the door row, an in-JVM read hands back an image
flavour and a null image, for the rest of the launch — **329 readings in half a, 97 in half b, 426
of 840 in the reference**.

That value is wrong. Launch b's control row — another process, launch a's JVM dead, no command run
yet — read `image:16x16:3cbc0a77`, the digest launch a had published. The bytes were on the
clipboard the whole time, and for any other application nothing was ever wrong.

**And the flip reverses without the content changing.** In the first run's b launch the value went
back from `image:null` to the exact digest that launch had published, between two rows, with no
row responsible and the digest identical. The only thing that changed is *which object answered the
read*: Java drops its local transferable on losing ownership, then reads its own published bytes
off the native clipboard and gets the right answer.

> A witness you own is a witness of your own object, not of the channel.

The row it happened on is `Process ▸ Batch ▸ Measure...`, corpus **340** — the same row where
[#177](https://github.com/aseeber/PyFiji/issues/177) measured the dialog dismisser parking itself
for the rest of the launch. One row, two always-on components, neither failure visible at the row.
That the row opens a Swing `JFileChooser` through the Windows shell is a plausible cause for both,
and it is a reading; what is measured is that the reader changed there.

## 3. The objection to save-and-restore that did not survive

The strongest design that is not a normalisation is save / set / run / restore, per row, and the
obvious objection is that the restore is lossy. **Measured, read-only: a plain-text clipboard on
this desktop offers 28 flavours and Java's own `SystemFlavorMap` names a native for all 28.** So
that objection fails, and the refusal rests on three other things: the human refused a harness
that writes the operator's clipboard at all; the read that must come *first* throws while a
foreign process holds the clipboard, and a save that fails is a clipboard destroyed rather than a
reading lost; and it buys one row's cell when PyFiji's own test can set its own clipboard for free.

The 28 is one clipboard at one moment. It is recorded because it is the *reason the objection
failed*, not as a general fact about clipboards.

## 4. What the harness owes, and what it already paid

1. **A witness on every row.** It has one. `sysclip` is in `after_all` on all 420 snapshotting rows
   of each half. The *joined* table drops it on 420 of 424, because `afterSide`'s union is *what a
   row moved* — so the one row that only ever **reads** the channel is, by construction, the row
   that cannot show it. The whole trajectory was measured and unqueryable.
2. **An honest witness.** It did not have one; it does now. The getter names the object that
   returned null (`image:null@…`) instead of asserting a state, and retries a read that lost a
   race, counting the retries in the env table rather than spelling them into a cell.
3. **A name on the cell whose input it is.** `run_order_tiers.KNOWN` has the row under the cause
   `a channel outside the JVM`, and that entry now points at the reader instead of prescribing a
   normalisation.

A reset is not on the list, and neither is an `excluded()`. `Edit ▸ Copy to System` stays in the
walk: it is the only row evidencing the write door, both its digests were predicted from source
before either was measured, and excluding it cannot change what launch b inherited **at row 1**.

## 5. What a port sees, and it is live today

`command_survey.PRODUCED` does not answer `sysclip`, so `observable` raises `Unmeasured` rather
than comparing 20 fields out of 21. #156 built that valve for a day when some row would carry the
key. **Four committed rows carry it now** — `Neuron (5 channels)`, `Home`, `Copy to System` and
`Start Animation [\]` — so a build ticket meeting any of them already gets the refusal, while the
comment saying no row carries it yet was still in the tree.

That is the right refusal and the wrong shape of answer: the cell's *input* is the operator's
clipboard, so a port that answered the key would be asserting against the desktop. What a build
ticket should assert on those four instead is
[#188](https://github.com/aseeber/PyFiji/issues/188)'s question, and the four rows are named there.
`unreset_channel.check()` fails if `sysclip` ever joins `PRODUCED`.

## 6. What this leaves open

* **The re-take.** The getter changed, so the four cells carrying the key change with it. The
  instrument is deliberately ahead of its table, which is #177's shape one turn on, and
  [#209](https://github.com/aseeber/PyFiji/issues/209) owns it. One prediction it can score: the
  class in `image:null@…` should read `ij.plugin.Clipboard`, derived from `Clipboard.java:106`
  passing `this` and the one detail of this ruling no committed byte measures.
* **~~Whether PyFiji reproduces the lazy transferable.~~ SETTLED: it does not.** ij1's clipboard
  image dies with its `ImagePlus` for any in-JVM reader, so ij1 answers its own `System Clipboard`
  row with *"Unable to convert image on system clipboard"* after its own `Copy to System` if the
  image has closed since. Qt's clipboard is eager and so is PyFiji's:
  [#211](https://github.com/aseeber/PyFiji/issues/211) ruled the render happens once, at copy time,
  on the count that **seven of ij1's own nine `setContents` sites are eager** and the two that are
  not are both this class's. `tools/clipboard_fidelity.py`, and §2 above is one of its premises.
* **What else outlives a JVM.** This module's population is one key.
  [#186](https://github.com/aseeber/PyFiji/issues/186) owns the rest.
