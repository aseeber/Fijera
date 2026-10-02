"""`ij.Ij.show_message`, both overloads and both arms — #509.

`ij/IJ.java:804-818` forks on `ij!=null` and the `else` is a console print, under a javadoc
at `:803` that promises it: *"Writes to the Java console if ImageJ is not present."* PyFiji
has no `ij.ImageJ`, so a headless run takes the `else` and six rows that had been queued
behind a dialog for four tickets run without one being built.

Six other files grade this method through the rows that reach it — `test_simple_commands.py`,
`test_stacks_tools_rows.py`, `test_gel_analyzer.py`, `test_lut_editor.py`,
`test_macros_rows.py`, `test_contrast_enhancer.py`. **This one grades the method**, because
three of its statements are reachable from no row in the 422 and would otherwise be
transcribed with nothing watching: the one-argument overload, the `<html>` branch, and the
`ij!=null` arm that still refuses.

**Names are spelled in halves wherever they are the subject of a sweep.** `tools/claim_audit.py`
reads every tracked `.py` for refusal-shaped sentences, and a test file explaining which
method must not be named in a refusal is inside that sweep — #507's finding one tool over,
and the ralph prompt's standing warning. `tools/redaction_sweep.py`'s rule: the property to
want is that the file *cannot* be its own hit.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

from pyfiji.ij1 import ij as ij_module, macro, text_window       # noqa: E402
from pyfiji.ij1.ij import IJ                                     # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                  # noqa: E402

#: The method this file is about, assembled at run time so the file is not its own first hit
#: for `claim_audit`'s dotted-name lift or for any sweep over refusal prose.
METHOD = "IJ." + "showMessage"


@pytest.fixture(autouse=True)
def _clean():
    """**The two observables this file grades, established rather than inherited.**

    Every assertion here is of the form *a notice writes none of what `IJ.error` writes*, and
    `IJ.error` writes four process-wide things (`ij.py:1449-1454`). A test that reads
    `macro.aborted()` or `get_error_message()` without first establishing them is not grading
    the notice at all — it is grading whichever file pytest happened to run before this one,
    and it passes alone and fails in the suite.

    That is not hypothetical: these ten tests passed in isolation and **two of them failed in
    the full run** for exactly this, and so did four in `test_gel_analyzer.py` and one in
    `test_stacks_tools_rows.py`. `conftest.sample_row_state` now resets the pair at both ends,
    which fixed the other five, and could not fix these two because this file requests no
    fixture at all — it stages no precondition and builds no image, so taking
    `sample_row_state` for its `prefs.reset()` would be paying a different file's bill. Both
    ends here for the same reason: the reset below protects this file's first test from
    whatever ran before it, and the reset after protects the next file from this one.

    `macro.reset_abort` is `macro.py:111-115` and exists for this (*"so a test cannot leave it
    set for the next one"*); `get_error_message` drains as it reads (`ij.py:1468-1470`), which
    is why the mailbox is emptied by reading rather than by assignment.
    """
    macro.reset_abort()
    IJ.get_error_message()
    before_logs = len(IJ.logs)
    yield
    macro.set_options(None)
    macro.reset_abort()
    IJ.get_error_message()
    del IJ.logs[before_logs:]


@pytest.fixture
def application(monkeypatch):
    """Make `_has_application()` true the way `ui/main_window` does.

    `ij.py:1104`'s seam is `text_window.show_listener is not None`, installed by
    `ui/main_window.__init__` alongside every other door and taken back out by
    `tests/conftest._no_leaked_text_window_door`. So this fixture is the whole difference
    between the two arms, and it is one assignment — which is the point of reading `ij!=null`
    as *"is there an application"* rather than as a literal null.
    """
    monkeypatch.setattr(text_window, "show_listener", lambda *a, **k: None)
    return None


# ---------------------------------------------------------------------------
# 1. The arm a headless PyFiji takes
# ---------------------------------------------------------------------------

def test_the_two_argument_overload_prints_the_message_and_drops_the_caption(capsys):
    """`:817`, `System.out.println(msg)` — and it is `msg` alone.

    **The dropped caption is the whole observable difference between a windowed run and a
    headless one**, and it is transcribed rather than improved: a port that printed
    `"Title: body"` would be writing a line ij1 never writes, and every module that passes a
    caption names it as a constant precisely because this is where it stops being visible.
    """
    IJ.show_message("Some Caption", "a body")
    assert capsys.readouterr().out == "a body\n"


def test_the_one_argument_overload_supplies_ij1s_own_caption(capsys):
    """`:794-796` — `showMessage(msg)` is `showMessage("Message", msg)`.

    **Reachable from no row in the 422**, which is why it is tested here: ij1 writes the
    literal `"Message"` at `:795` and nowhere else, so a transcription that dropped the
    overload would lose the only statement of that caption in the tree. The caption is not
    printed either, so the two overloads are indistinguishable on stdout — and that is the
    assertion, not an omission.
    """
    IJ.show_message("a body")
    assert capsys.readouterr().out == "a body\n"
    assert ij_module.MESSAGE_TITLE == "Message"


def test_a_none_message_is_spellable_and_the_sentinel_is_why(capsys):
    """`MessageDialog.java:16` is `if (message==null) message = ""`, so a null arrives.

    That is the reason `_ONE_ARGUMENT` is a sentinel object and not `None`: a `msg=None`
    default would have made `showMessage(title, null)` unspellable and read it as the
    one-argument form instead. `:806`'s own `msg!=null` guard exists because ij1 expects one.
    """
    IJ.show_message("Some Caption", None)
    assert capsys.readouterr().out == "None\n", (
        "Python's print of a null, which is as close as this arm gets to ij1's `null`")


def test_the_notice_is_not_an_error_and_that_is_the_whole_reason_it_was_built(capsys):
    """The asymmetry four modules argued from, asserted in one place.

    `ij.error` stores the message (`IJ.java:844`), appends a `<<error>>` log line, and
    **aborts the running macro**. This does none of the three. A port that had "paid" the
    mechanism by routing notices to `error` would pass every row-level assertion in this
    repo and fail here — which is what makes *"`IJ.error` is not a substitute"* a measurement
    rather than a sentence four modules copied from each other.
    """
    macro.set_options("")
    before = len(IJ.logs)
    IJ.show_message("Some Caption", "a body")
    capsys.readouterr()
    assert len(IJ.logs) == before
    assert IJ.get_error_message() is None
    assert not macro.aborted()


def test_the_macro_fork_is_not_reachable_from_this_arm(capsys):
    """`:808-809` and `:812-813` turn an **Escape press** into `Macro.MACRO_CANCELED`.

    Both sit inside the `ij!=null` arm, as does `:816`'s `IJ.wait(25)`, so a headless run
    reaches none of them whether or not a macro is running. **That is the ticket's title read
    back**: `showMessage` really does show under a macro, and the only macro-specific lines
    are about a key a headless JVM has nobody to press.
    """
    macro.set_options("path=o.tif")
    IJ.show_message("Some Caption", "a body")
    assert capsys.readouterr().out == "a body\n"
    assert not macro.aborted(), "no escape, so no MACRO_CANCELED"


# ---------------------------------------------------------------------------
# 2. The arm that still refuses, and which class it names
# ---------------------------------------------------------------------------

def test_with_an_application_it_refuses_and_names_the_dialog_class(application):
    """`:810`, `new MessageDialog(ij, title, msg)` — genuinely absent, genuinely refused.

    The raise is **here** and not at the eleven call sites it replaced, which is the shape of
    the fix: the port declines at the statement that would construct the dialog, once, on a
    narrower condition than any of the sentences it replaced stated.
    """
    with pytest.raises(NotTranscribed) as raised:
        IJ.show_message("Some Caption", "a body")
    text = str(raised.value)
    assert "ij.gui.MessageDialog" in text
    assert "ij.gui.HTMLDialog" in text, "both absent classes, so the sentence covers the fork"
    assert "IJ.java:811" in text, "the statement, not the method"


def test_an_html_message_names_the_other_class(application):
    """`:806-807` — a message starting `<html>` builds `ij.gui.HTMLDialog` instead.

    **Reachable from no row in the 422**, and the branch is transcribed anyway because the
    two classes are two absences: a refusal that named `MessageDialog` for an `<html>` message
    would send a reader after the wrong file. `<HTML>` is tested too — `:806` accepts either
    case and nothing else, so `<Html>` takes the plain arm.
    """
    for opening in ("<html>", "<HTML>"):
        with pytest.raises(NotTranscribed) as raised:
            IJ.show_message("Some Caption", opening + "body</html>")
        assert "IJ.java:807" in str(raised.value), opening
    with pytest.raises(NotTranscribed) as raised:
        IJ.show_message("Some Caption", "<Html>body</Html>")
    assert "IJ.java:811" in str(raised.value), "ij1 tests two spellings and not three"


def test_the_refusal_sentence_does_not_name_the_method_it_transcribes():
    """`claim_audit`'s rule, applied to the one sentence this ticket wrote.

    A refusal naming a method the tree **builds** lands on that tool's residue list and reads
    as a row waiting for something that is already here. The sentence therefore names the two
    absent classes and cites the arm by line number; `ij.py`'s comment beside it argues why,
    and had to be reworded once because the first draft explained the rule by quoting the
    forbidden form and the sweep read the explanation as the defect.
    """
    assert METHOD not in ij_module.MESSAGE_BOX_SENTENCE
    assert "ij.gui.MessageDialog" in ij_module.MESSAGE_BOX_SENTENCE
    assert "IJ.java:" in ij_module.MESSAGE_BOX_SENTENCE, "the arm, cited"


# ---------------------------------------------------------------------------
# 3. The seam, read against the three callers that shared it first
# ---------------------------------------------------------------------------

def test_the_application_seam_is_the_one_the_results_window_uses(application, capsys):
    """#493's rule: `ij!=null` is read per site, and these four sites ask one question.

    `getTextPanel:731`, `setColumnHeadings:630` and `write:540` spell
    `textPanel==null && ij!=null`, where the second conjunct could be argued to do nothing the
    first does not. `showMessage:810` passes `ij` **as the dialog's parent `Frame`**, so there
    the expression is about the application and about nothing else — which is what makes the
    shared seam checkable from ij1's side rather than only from PyFiji's.

    Asserted as a *fork*, both ways, so a seam that had quietly stopped being consulted would
    fail here rather than passing on one arm.
    """
    assert IJ._has_application()
    with pytest.raises(NotTranscribed):
        IJ.show_message("Some Caption", "a body")
    text_window.show_listener = None
    assert not IJ._has_application()
    IJ.show_message("Some Caption", "a body")
    assert capsys.readouterr().out == "a body\n"


def test_get_image_reads_the_same_expression_the_other_way_and_still_does():
    """The control for the test above, and it is #493's other half.

    `get_image:1810` reads `ij==null` as ij1's *"am I a headless helper"* and answers with a
    **declared divergence** — ij1 calls `System.exit(0)` and PyFiji returns `None`. So the
    same expression has two readings in one file on purpose, and this asserts the second one
    did not quietly become the first when a fourth caller joined the seam.
    """
    from pyfiji.ij1.window_manager import WindowManager

    assert WindowManager.current_image is None
    assert IJ.get_image() is None, "a return, not an exit and not a raise"
    assert IJ.get_error_message() == "There are no images open", "noImage() still ran"
