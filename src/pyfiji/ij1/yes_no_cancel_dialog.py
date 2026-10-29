"""TRANSCRIPTION — ij/gui/YesNoCancelDialog.java, the three-button modal.

142 lines of raw `java.awt.Dialog`, and the smallest window class ij1 has that is not a
`GenericDialog`: a `MultiLineLabel` in a north panel, three `Button`s in a south one, and
three answers carried out of it as two booleans. Eleven ij1 files construct one —
`IJ`, `ImageWindow`, `Functions`, `Analyzer`, `ContrastAdjuster`, `Editor`, `RoiManager`,
`ThresholdAdjuster`, `Histogram`, `NextImageOpener` and `TextWindow` — which is why it is
built here as a class and not inside the one row that first needed it
([#620](https://github.com/aseeber/PyFiji/issues/620)).

**THE CONSTRUCTOR IS THE WHOLE API.** `:62-65` is `pack(); requestFocusInWindow();
centerOnImageJScreen(this); show();` — so `new YesNoCancelDialog(...)` *blocks*, and the
caller's next statement reads `cancelPressed()` off an object whose window is already gone.
Every call site in ij1 is that shape:

    YesNoCancelDialog d = new YesNoCancelDialog(parent, title, msg);
    if (d.cancelPressed()) ...
    else if (d.yesPressed()) ...

`show_listener` below is therefore called from `__init__`, which is the one place a
transcription of this class can put it without inventing a method ij1 does not have.

**THERE IS NO MACRO ESCAPE.** `GenericDialog.showDialog` disposes without showing under
`Macro.getOptions()` (`GenericDialog.java:1509-1512`) and `IJ.showMessage` prints to the
console when there is no application (`IJ.java:816-817`). This class has neither: no
`ij==null` arm, no options test, nothing to read an answer out of. That is why
`tools/command_effects.js:101` had to run a *dismisser* thread for the whole launch, and it
is why `docs/wayfinder/command-effects.tsv:10` carries a `dlg=` term at all.

**AND THAT IS ALSO WHY `ij.IJ.showMessageWithCancel` WAS NEVER THIS CLASS.** It was a
declared site of the `a modal message box` mechanism from
[#334](https://github.com/aseeber/PyFiji/issues/334) to this ticket, and
`IJ.java:876-881` is four statements over a `GenericDialog` —
[#167](https://github.com/aseeber/PyFiji/issues/167) found that and `ij.py`'s own docstring
has said *"**this** one is not that class and never was"* ever since. The site set was not
re-read, so a built method of a different class sat in the mechanism's reach for 286
tickets. See `docs/wayfinder/the-message-box.md` §10.

THE RELABELLING, AND WHY NO ROW OF THIS CLASS SHOWS A BUTTON SAYING "Yes"
========================================================================
`:33-41` is a **message** test, not a caller's choice:

    if (msg.startsWith("Save")) {
        yesB = new Button("  Save  ");
        noB = new Button("Don't Save");
        cancelB = new Button("  Cancel  ");
    } else {
        yesB = new Button(yesLabel);
        noB = new Button(noLabel);
        cancelB = new Button(" Cancel ");
    }

So the four-argument constructor's `yesLabel`/`noLabel` are **discarded** whenever the
message happens to begin with those four characters, and the two arms spell Cancel
differently — `"  Cancel  "` against `" Cancel "`, two spaces against one. `File ▸ Open
Next`'s message is *"Save changes to \\"s.tif\\"?"*, so that row's buttons are
Save / Don't Save / Cancel and the class name in its cell is the only place the word *Yes*
appears at all.

**This decides which button the reference pressed.** `command_effects.js:807`'s
`CANCEL_ORDER` is `["cancel", "don't save", "no", "ok", "yes", "close"]` and the dismisser
takes the first label it finds, so on *any* message it presses Cancel — the relabelling
changes which of the other two it would have fallen through to and never the answer.

THE BUTTON ORDER IS A PLATFORM TEST AND THE PREFERENCE HALF IS A NAMED ABSENCE
=============================================================================
`:48` is `if (IJ.isWindows() || Prefs.dialogCancelButtonOnRight)`, and the two arms are
`yes, no, cancel` against `no, cancel, yes`. ADR 0001 pins the fidelity target to a
Windows desktop, so the first disjunct is true at every call this port can make and
`Prefs.dialogCancelButtonOnRight` — which `ij1/prefs.py` does not hold — is unobservable
here. Written as the disjunction with the second half named rather than as a bare `True`,
because a bare `True` is a claim about ij1 that the source does not make.

`:57-58`'s `if (IJ.isMacintosh()) setResizable(false)` is the same shape going the other
way: false on this platform, so the dialog is resizable here and ij1's own exception for
one platform is recorded and not taken.

FOUR KEYS, AND ENTER IS THE ONE THAT READS THE FOCUS
====================================================
`keyPressed:90-113` is installed on the three **buttons** (`:45-47`) and not on the dialog,
which in AWT is the same arrangement — a focused button is what delivers the key:

* `VK_ENTER` — whichever button has the focus, and the **else** is Yes. So Enter on a
  dialog nobody has tabbed is Yes, because `:63`'s `requestFocusInWindow` and `:125`'s
  first-paint `requestFocus` both put the focus there. `tools/recorded_defaults.py:56-57`
  is where that was read, and it is the reason this class is listed as having *no default
  to accept*: it has a default, and the default is one of three answers rather than an OK.
* `VK_Y` or `VK_S` — yes. **`S` for Save**, which is the relabelled arm's accelerator and
  which works just as well on a message that never says Save.
* `VK_N` or `VK_D` — no. `D` for *Don't Save*, same arrangement.
* `VK_ESCAPE` or `VK_C` — cancel, **and `IJ.resetEscape()`**, which is the one statement in
  this class with an effect outside it: the escape press is consumed here so that a macro
  or a filter polling `IJ.escapePressed()` afterwards does not see it a second time.

`keyReleased:115-118` is `IJ.setKeyUp(keyCode)` and `:92` is `IJ.setKeyDown(keyCode)`.
Neither exists in this port — `ij1/image_writer.py:90`'s rule for a flag with no reader,
applied to a pair with no store at all — so both are named here and the key arms below
carry their other statements.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **`paint(Graphics)`** (`:122-128`) — `super.paint(g)` and a one-shot `yesB.requestFocus()`
  behind `firstPaint`. The focus it sets is the focus `:63` already asked for; it exists
  because `requestFocusInWindow` can fail on a window that is not yet showing. `ui/` asks
  Qt for the focus once, at the same point in the sequence, so the second request has
  nothing to add and a `firstPaint` field would be a flag with one writer.
* **`GUI.scale(this)`** (`:61`) — `ij1/gui.py` already names this: `Prefs.getGuiScale()` is
  1 on this install and ADR 0001 pins it, so `GUI.java:176-177` returns before touching a
  component. Named rather than written for the reason that module gives.
* **The six empty `WindowListener` methods** (`:135-140`). `windowClosing` is transcribed
  because it is an answer; the other six are the interface.

[#620](https://github.com/aseeber/PyFiji/issues/620).
"""
from __future__ import annotations

from pyfiji.ij1 import multi_line_label
from pyfiji.ij1.ij import IJ

#: `:14` — the three-argument constructor's `this(parent, title, msg, "  Yes  ", "  No  ")`.
#: The padding is ij1's own and is how an AWT `Button` is widened without a layout term.
DEFAULT_YES_LABEL = "  Yes  "
DEFAULT_NO_LABEL = "  No  "

#: `:40` — the `else` arm's Cancel, **one** space each side.
CANCEL_LABEL = " Cancel "

#: `:33` — the four characters that throw the caller's labels away. A constant because
#: it is a test on the *message* and every reader of this module has to be told that.
SAVE_PREFIX = "Save"

#: `:34-36` — the relabelled arm, and note the second spelling of Cancel: **two** spaces
#: each side, against `CANCEL_LABEL`'s one. Two statements in ij1, two constants here.
SAVE_YES_LABEL = "  Save  "
SAVE_NO_LABEL = "Don't Save"
SAVE_CANCEL_LABEL = "  Cancel  "

#: `:27` — `new Font("Dialog", Font.PLAIN, 14)`, set on the `MultiLineLabel` and on
#: nothing else. **14 and not 12**: `GenericDialog` takes the ImageJ frame's font
#: (`GenericDialog.java:107-108`, which `ui/generic_dialog.DIALOG_FONT_SIZE` resolves to
#: 12), and this class chooses its own two points larger. `Font.PLAIN` is the style and is
#: the default, so the pair is what `ui/fonts.ij_font` needs and nothing more.
MESSAGE_FONT = ("Dialog", 14)

#: `java.awt.event.KeyEvent`'s codes for the seven keys `keyPressed` tests, spelled here
#: rather than imported from a toolkit because the handler takes a **code** and `ui/` has
#: to translate Qt's into these. `VK_ENTER` is 10 and not 13: AWT's Enter is the line feed.
VK_ENTER = 10
VK_ESCAPE = 27
VK_C = 67
VK_D = 68
VK_N = 78
VK_S = 83
VK_Y = 89


#: Called with the dialog; must show it **modally** and return only once the user has
#: dismissed it, having set `cancel_pressed`/`yes_pressed` through one of the answer
#: methods below. `ui/yes_no_cancel_dialog.py` installs it, `tests/conftest.py` clears it
#: after every test, and `__init__` raises rather than guessing when it is `None` —
#: because this class, alone among the modal shapes here, has nothing to guess with.
show_listener = None


class YesNoCancelDialog:
    """YesNoCancelDialog, YesNoCancelDialog.java:8-142. A modal `java.awt.Dialog`.

    **`cancel_pressed` and `yes_pressed` are fields here where ij1 has a field and a getter
    of the same name** (`:10`, `:77-84`). The getters have no body beyond the read, so the
    collapse is exact; the pair is kept as two booleans rather than one tri-state because
    ij1's own `windowClosing` sets only one of them and a reader that asked *which button*
    would be inventing a third state for the close box.

    The third answer is **both false**, which is the No arm, and that is why no caller in
    ij1 ever tests for No directly: `NextImageOpener.open:93-101` and `IJ.setupDialog:1273
    -1289` both test cancel, then yes, then fall through.
    """

    def __init__(self, parent, title, msg,
                 yes_label=DEFAULT_YES_LABEL, no_label=DEFAULT_NO_LABEL):
        """`:13-66`, both constructors — the three-argument one is `this(...)` at `:14`.

        `parent` is the dialog's owner `Frame`, and the call sites disagree about what it
        is: `NextImageOpener.java:92` passes `imp0.getWindow()` (an image window) and
        `IJ.java:1271` passes `getInstance()` (the application). Carried rather than used,
        for `ui/generic_dialog.py`'s reason — ij1 gets its stacking from app-modality and
        the Qt parent is mechanism rather than transcription — but kept on the object
        because it is the one argument that differs between the eleven callers and because
        `windowClosing` is the only thing that can tell a parentless dialog from an owned
        one.

        **The commented-out `[NON_BLOCKING]` block at `:19-22`** is ij1's own dead code: a
        message carrying that token would have cleared the modality and had the token
        stripped. It is commented out in 1.54p, so a message containing it shows the token.
        Recorded here rather than transcribed, because transcribing a comment is a claim no
        test can tell from its absence.
        """
        self.parent = parent
        self.title = title
        self.msg = msg

        # `:26-28` — the north panel's one child. `MultiLineLabel` splits on newlines and
        # measures nothing until somebody hands it a font metric; nothing does here, which
        # is why `multi_line_label.py`'s `setText`/`setFont` item survives this class
        # arriving. See that module's absence list, which says so at the item.
        self.message = multi_line_label.MultiLineLabel(msg)
        # `:27` — `message.setFont(...)` on the statement after the construction, so the
        # re-`measure()` that `MultiLineLabel.setFont` would do runs over `line_height ==
        # 0` and has nothing to recompute. Stored, which is the same observable with one
        # method fewer.
        self.message_font = MESSAGE_FONT

        #: `:10` — the two answers, and both false is No.
        self.cancel_pressed = False
        self.yes_pressed = False

        if msg.startswith(SAVE_PREFIX):                      # :33
            self.yes_label = SAVE_YES_LABEL                  # :34
            self.no_label = SAVE_NO_LABEL                    # :35
            self.cancel_label = SAVE_CANCEL_LABEL            # :36
        else:
            self.yes_label = yes_label                       # :38
            self.no_label = no_label                         # :39
            self.cancel_label = CANCEL_LABEL                 # :40

        # `:48` — `IJ.isWindows() || Prefs.dialogCancelButtonOnRight`. The second disjunct
        # is the named absence; see the module docstring.
        if IJ.is_windows():                                  # :48
            self.button_order = ("yes", "no", "cancel")      # :49-51
        else:
            self.button_order = ("no", "cancel", "yes")      # :53-55

        # `:57-58` — `if (IJ.isMacintosh()) setResizable(false)`. False on this platform,
        # so the dialog is resizable, which is the arm ij1 takes everywhere but one.
        self.resizable = not IJ.is_macintosh()               # :57-58

        #: `:63` — `yesB.requestFocusInWindow()`. The focus matters because `keyPressed`
        #: reads it: Enter on an untouched box is Yes precisely because of this line.
        self.focus_owner = "yes"                             # :63

        #: `dispose()`'s other half, set by the host so `close_dialog` can take the window
        #: down from inside an answer. `None` until something shows the dialog, which is
        #: the state every arm below is written against.
        self.disposer = None

        #: Whether `close_dialog` has run. Read by the host's close handler, so that
        #: `accept()` on the way out of an answer is not mistaken for the title bar's X.
        self.disposed = False

        # `:62-65` — `pack(); requestFocusInWindow(); centerOnImageJScreen(this); show();`
        # The whole constructor blocks here, which is what makes the two booleans readable
        # on the statement after the `new`.
        if show_listener is None:
            raise RuntimeError(
                "YesNoCancelDialog has no way to show anything: "
                "yes_no_cancel_dialog.show_listener is unset. This class has no macro arm "
                "and no ij==null arm — unlike GenericDialog.showDialog "
                "(GenericDialog.java:1509-1512) and IJ.showMessage (IJ.java:816-817), its "
                "three buttons are the whole return value — so there is nothing to answer "
                "with. Install ui/yes_no_cancel_dialog (the application does) or set a "
                f"listener (a test does). title={title!r} msg={msg!r}")
        show_listener(self)                                  # :65

    def action_performed(self, source):
        """actionPerformed, YesNoCancelDialog.java:68-74.

            if (e.getSource()==cancelB) cancelPressed = true;
            else if (e.getSource()==yesB) yesPressed = true;
            closeDialog();

        **The No button has no arm**, which is the whole of how three answers fit in two
        booleans: it falls past both tests and closes with neither set.

        `source` is one of `"yes"`, `"no"`, `"cancel"` — the button's role rather than the
        widget, because the widget lives in `ui/` and the three are not otherwise
        distinguishable from this layer.
        """
        if source == "cancel":                               # :69
            self.cancel_pressed = True                       # :70
        elif source == "yes":                                # :71
            self.yes_pressed = True                          # :72
        self.close_dialog()                                  # :73

    def close_dialog(self):
        """closeDialog, YesNoCancelDialog.java:86-88 — `dispose()`, and nothing else.

        Package-private in ij1 and called from four places in this file. The indirection
        exists there for no reason the source gives; it is kept because every one of those
        four call sites is transcribed below and collapsing it would make four statements
        into four different ones.
        """
        self.disposed = True
        if self.disposer is not None:
            self.disposer()                                  # :87

    def key_pressed(self, key_code):
        """keyPressed, YesNoCancelDialog.java:90-113 — four arms over a key **code**.

        `:92`'s `IJ.setKeyDown(keyCode)` is a named absence: this port has no key-state
        store, so the modifier bookkeeping every ij1 window does on every keystroke has
        nowhere to go. It runs *before* the four tests and unconditionally, so a key this
        method ignores still reaches it in ij1 and still does nothing here.

        **Enter reads the focus and the fall-through is Yes** (`:93-102`). The three arms
        are not symmetric: Cancel sets `cancelPressed`, No sets nothing, and *everything
        else* — which includes a dialog whose focus is still where `:63` put it — sets
        `yesPressed`. So `Enter` is Yes on an untouched box, which is what
        `docs/wayfinder/recorded-defaults.md:167-169` records and why this class is
        described there as having no default to accept: the default is an answer.

        `:111`'s `IJ.resetEscape()` is the one statement here with an effect outside the
        dialog, and it is on the Escape arm only — `VK_C` reaches it too, because the two
        share an arm, so pressing `c` clears a pending escape exactly as Escape does.
        """
        if key_code == VK_ENTER:                             # :93
            if self.focus_owner == "cancel":                 # :94
                self.cancel_pressed = True                   # :95
                self.close_dialog()                          # :96
                return
            if self.focus_owner == "no":                     # :97
                self.close_dialog()                          # :98
                return
            self.yes_pressed = True                          # :100
            self.close_dialog()                              # :101
            return
        if key_code in (VK_Y, VK_S):                         # :103
            self.yes_pressed = True                          # :104
            self.close_dialog()                              # :105
            return
        if key_code in (VK_N, VK_D):                         # :106
            self.close_dialog()                              # :107
            return
        if key_code in (VK_ESCAPE, VK_C):                    # :108
            self.cancel_pressed = True                       # :109
            self.close_dialog()                              # :110
            IJ.reset_escape()                                # :111

    def key_released(self, key_code):
        """keyReleased, YesNoCancelDialog.java:115-118 — `IJ.setKeyUp(keyCode)` alone.

        Whole-body named absence: the method's one statement is the other half of `:92`'s
        store, and this port has neither half. Written rather than dropped because `ui/`
        subscribes to both edges and a port that silently had no release handler would be
        a difference from ij1 that nothing could see.
        """

    def window_closing(self):
        """windowClosing, YesNoCancelDialog.java:130-133 — **the close box is Cancel**.

        Two statements, and they are `actionPerformed`'s cancel arm without the test. So a
        caller cannot tell the title bar's X from the Cancel button, which is what makes
        `NextImageOpener`'s *"Canceled"* the safe answer for a dialog the user walked away
        from.
        """
        self.cancel_pressed = True                           # :131
        self.close_dialog()                                  # :132
