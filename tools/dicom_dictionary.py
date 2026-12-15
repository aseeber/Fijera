"""Regenerate and check `ij1/dicom_dictionary.txt` — ij1's built-in DICOM tag table.

`DicomDictionary` is a class with one field: `String[] dict`, 5126 entries of the form
`"XXXXXXXX=VRName"` (`DICOM.java:990-6115`). With the class that holds them (`:979-6118`)
that is **5140 of the 6118 lines, or 84%**, of the file #55 was scoped against — and it is a
data table rather than logic, which is the single most useful thing to know before starting
that ticket.

`getDictionary()` turns the array into a `Properties` by position and not by parsing::

    for (int i=0; i<dict.length; i++)
        p.put(dict[i].substring(0,8), dict[i].substring(9));

So the committed asset is the same 5126 lines, one per line, and
`dicom.builtin_dictionary()` splits them at 8/9 exactly as above. It is deliberately
**not** read with `prefs.parse_properties`: that is ij1's parser for the *other* route,
the optional `DICOM_Dictionary.txt` override at `DICOM.java:300-312`, which really does
go through `Properties.load` and so really does unescape. Two representations of one
table, two parsers, and ij1 has both.

Panes:

    python tools/dicom_dictionary.py            # summarise the committed table
    python tools/dicom_dictionary.py --check    # shape + digest, and diff a source tree
    python tools/dicom_dictionary.py --write    # re-extract from build/ij1src

`--check` needs no ij1 source and no Fiji. Where a source tree *is* present it also
re-extracts and diffs, which is the only thing that can catch a table edited by hand.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSET = ROOT / "src" / "pyfiji" / "ij1" / "dicom_dictionary.txt"

#: Wherever an unpacked `ij-1.54p` source tree happens to be. Not committed — the tree is
#: 5.9 MB and `docs/agents/measuring.md` §2 says how to fetch it — so `--write` is the pane
#: that needs it and `--check` degrades to the digest when it is absent.
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "DICOM.java"

#: SHA-256 of the committed asset. The point of pinning it here rather than only in a test
#: is that `--check` is what the ticket's own acceptance runs.
DIGEST = "7bfc6fbdd701806662bb64d47c8cacad5294e9ffcb68d6a7c1983201a7e58f08"

#: `DicomDecoder`'s own VR constants, plus `DL` — which is in the dictionary and **not** in
#: the decoder, so a tag whose dictionary VR is `DL` falls to `getHeaderInfo`'s `default:`
#: arm. Only the three `FFFE` entries carry it, and all three return before the switch.
VR_NAMES = {
    "AE", "AS", "AT", "CS", "DA", "DS", "DT", "FD", "FL", "IS", "LO", "LT", "PN",
    "SH", "SL", "SS", "ST", "TM", "UI", "UL", "US", "UT", "OB", "OW", "SQ", "UN",
    "QQ", "OF", "OL", "OD", "UC", "UR", "OV", "SV", "UV", "DL",
}


def extract(java_path: pathlib.Path) -> list[str]:
    """The `dict` array's string literals, in source order.

    Anchored on `String[] dict = {` rather than on the class, because `DicomDictionary`
    also has `getDictionary()` above the array and a `"00080018"`-shaped literal there
    would be indistinguishable from an entry.
    """
    src = java_path.read_text(encoding="utf-8", errors="replace")
    body = src[src.index("String[] dict = {"):]
    return re.findall(r'"([^"]*)"', body)


def _normalized_bytes(path: pathlib.Path = ASSET) -> bytes:
    """Read path with CRLF normalized to LF so SHA-256 is invariant across line endings."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def load(path: pathlib.Path = ASSET) -> list[str]:
    """The committed asset's lines, as `extract` would have produced them.

    `splitlines()` and not a `read().split("\\n")`, so a stray CR from a Windows checkout
    does not become part of a tag name — which would be invisible in every digest that
    matters and wrong in every `img.prop`.
    """
    return path.read_text(encoding="utf-8").splitlines()


def findings(rows: list[str] | None = None, digest: str | None = None,
             fresh: list[str] | None = None) -> list[str]:
    """Every complaint about the table, each tagged. `fresh=None` means no ij1 source."""
    bad: list[str] = []
    if rows is None:
        rows = load()
    if digest is None:
        digest = hashlib.sha256(_normalized_bytes(ASSET)).hexdigest()
    if len(rows) != 5126:
        bad.append(f"count: expected 5126 entries, got {len(rows)}")
    seen = {}
    for i, row in enumerate(rows):
        if len(row) < 11 or row[8] != "=":
            bad.append(f"shape: line {i + 1}: not `XXXXXXXX=VR…`: {row!r}")
            continue
        key, value = row[:8], row[9:]
        if not re.fullmatch(r"[0-9A-Fx]{8}", key):
            bad.append(f"key: line {i + 1}: key {key!r} is not eight hex digits or `x`")
        if value[:2] not in VR_NAMES:
            bad.append(f"vr: line {i + 1}: {value[:2]!r} is not a VR")
        if key in seen:
            bad.append(f"dup: line {i + 1}: key {key} repeats line {seen[key] + 1}")
        seen[key] = i
    if digest != DIGEST:
        bad.append(f"digest: {digest} != pinned {DIGEST}")
    if fresh is not None and fresh != rows:
        bad.append(f"drift: re-extracted {len(fresh)} entries differ from the asset")
    return bad


def problems(rows: list[str]) -> list[str]:
    """Everything the table has to be for `getDictionary()`'s positional split to work."""
    return findings(rows, digest=DIGEST)


def main(argv):
    if "--write" in argv:
        rows = extract(JAVA)
        ASSET.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {len(rows)} entries to {ASSET.relative_to(ROOT)}")
        print("sha256", hashlib.sha256(_normalized_bytes(ASSET)).hexdigest())
        return 0

    rows = load()
    digest = hashlib.sha256(_normalized_bytes(ASSET)).hexdigest()
    wildcards = [r for r in rows if "x" in r[:8]]

    if "--check" not in argv:
        print(f"{len(rows)} entries, sha256 {digest[:16]}…")
        print(f"{len(wildcards)} keys hold a literal `x` and so are unreachable "
              f"by an exact-match lookup")
        print(f"{sum(len(r) == 11 for r in rows)} entries whose name is empty "
              f"(the VR and nothing else)")
        return 0

    fresh = extract(JAVA) if JAVA.exists() else None
    bad = findings(rows, digest, fresh)
    for line in bad:
        print("  BAD", line)
    if fresh is not None and not any(b.startswith("drift") for b in bad):
        print(f"  ok  re-extracted from {JAVA.name} and identical")
    elif fresh is None:
        print(f"  --  no ij1 source at {JAVA.relative_to(ROOT)}; digest only")
    if bad:
        return 1
    print(f"  ok  {len(rows)} entries, digest pinned, positional split sound")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
