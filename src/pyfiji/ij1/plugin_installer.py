"""TRANSCRIPTION — ij/plugin/PluginInstaller.java, its `download(String, String)` only.

`PluginInstaller` is ij1's installer for plugins, macros and scripts dragged onto the
window or opened through `Plugins ▸ Install...`. **None of that is here.** What is
here is the one static method the rest of ij1 borrows as a general-purpose fetch:
`cacheSampleImages` calls `PluginInstaller.download(url, null)` for each of the 36
samples (`URLOpener.java:169`), which is how #48 arrives at this file.

A module for one method of a class whose main job is not transcribed follows the
one-module-per-file rule (`ij1/__init__.py`): a citation to
`PluginInstaller.java:152` has to resolve to exactly one module, and folding this into
`url_opener.py` would have put ij1's *caller* and ij1's *callee* in the same file.
`install`, `run`, `download(File)`, `getToolName` and the tool/library placement rules
are all absent, and the docstring below names what that leaves unreachable.

TWO DEFECTS REPRODUCED, BOTH BECAUSE THEY ARE INVISIBLE UNTIL THEY ARE NOT
-------------------------------------------------------------------------
* **A short read returns a zero-padded buffer.** ij1 allocates `new byte[len]` from
  the `Content-Length` header and breaks out of the loop when the stream ends early
  (`:170-176`), so a truncated transfer yields a full-length array with zeros on the
  end rather than an error. The caller has no way to tell. Reproduced literally.
* **A failed fetch reports through a dialog and returns null** (`:182-188`), so
  `cacheSampleImages` skips that file and carries on. One unreachable host means one
  dialog and 35 samples, not an exception. The *text* of that dialog is a declared
  divergence — see the comment in the `except` clause, since ij1's `""+e` is a Java
  `Throwable.toString()` and Python has no equivalent taxonomy.

`IJ.showProgress(1.0)` in the `finally` (`:188-190`) fires on both paths, which is
what stops a failed download leaving the bar part-full.
"""
from __future__ import annotations

from urllib.parse import urlsplit
from urllib.request import urlopen

from pyfiji.ij1.ij import IJ

#: `:153` — 50 MB, and it is a *fallback length* rather than a cap on the transfer.
#: It is only ever used when the server sends no `Content-Length`, in which case ij1
#: allocates 50 MB up front and trims to what arrived. Every one of the 36 samples
#: sends a length, so this is unreached from `Cache Sample Images ` and transcribed
#: anyway: the name `maxLength` reads like a limit and the code does not use it as one.
MAX_LENGTH = 52428800


def url_file(url_string):
    """`URL.getFile()` — the path, plus `?query` when there is one.

    Reached only when `download`'s `name` argument is non-null, which
    `cacheSampleImages` never passes (`URLOpener.java:169` hands it `null`). So no
    status line in this module fires for the sample cache; the only one the row shows
    is the `i+1/n` its own loop writes.
    """
    parts = urlsplit(url_string)
    return parts.path + ("?" + parts.query if parts.query else "")


def download(url_string, name):
    """`PluginInstaller.download(String urlString, String name)`, `:152-198`.

    Returns the bytes, or `None` after reporting through `IJ.error` — never raises,
    which is what lets the caller's `if (data==null) continue` be the whole of its
    error handling.

    `name` is a display string and a **flag**: non-null turns on the two status lines
    (`:167-168`, `:177-178`, `:191`), null suppresses them. The progress bar is
    reported either way (`:179`).
    """
    unknown_length = False
    data = None
    n = 0
    try:
        response = urlopen(url_string)                      # :159, :163  noqa: S310
        length = response.length                            # :164
        if length is None:
            length = -1
        unknown_length = length < 0                         # :165
        if unknown_length:                                  # :166
            length = MAX_LENGTH
        if name is not None:
            IJ.show_status("Downloading " + url_file(url_string))    # :167-168
        buffer = bytearray(length)                          # :170
        while n < length:                                   # :172
            chunk = response.read(length - n)               # :173
            if not chunk:                                   # :174-175 — count<0
                break
            buffer[n:n + len(chunk)] = chunk
            n += len(chunk)                                 # :176
            if name is not None:                            # :177-178
                IJ.show_status(f"Downloading {name} "
                               f"({n // 1024}/{length // 1024}k)")
            IJ.show_progress_index(n, length)               # :179
        response.close()                                    # :181
        data = bytes(buffer)
    except Exception as e:                                   # :182  noqa: BLE001
        # `:183` is `String msg = "" + e`, which is `Throwable.toString()` — the
        # exception's **class name** and then its message. DECLARED DIVERGENCE, because
        # it cannot be reproduced exactly and it is load-bearing: Java's name is fully
        # qualified (`java.io.FileNotFoundException`) where Python's is not, and Java's
        # `FileNotFoundException` carries the URL in its message while urllib's
        # `HTTP Error 404: Not Found` does not. So the `://` test on the next line fires
        # *more often* here than in ij1 — the URL gets appended where ij1 already had
        # one. The text differs; that every failure names its URL exactly once does not.
        msg = f"{type(e).__name__}: {e}"                    # :183
        if "://" not in msg:                                # :184-185
            msg += "\n   " + url_string
        IJ.error("Plugin Installer", msg)                   # :186
        return None                                         # :187
    finally:
        IJ.show_progress(1.0)                               # :188-190
    if name is not None:
        IJ.show_status("")                                  # :191
    if unknown_length:                                      # :192-197
        data = data[:n]
    return data                                             # :198
