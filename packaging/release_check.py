"""Pre-release verification gate for Fijera (formerly PyFiji).

    python packaging/release_check.py
    python packaging/release_check.py --wheel dist/fijera-0.7.0-py3-none-any.whl
    python packaging/release_check.py --sdist dist/fijera-0.7.0.tar.gz
    python packaging/release_check.py --accel-wheel PATH
    python packaging/release_check.py --artifacts-only --accel-sdist PATH
    python packaging/release_check.py --dist dist

Verifies version consistency, required license and governance files, one-folder
packaging prerequisites, display-free public imports, headless CLI smoke checks,
and any supplied wheel, sdist, or one-folder distribution bundle.
"""
from __future__ import annotations

import argparse
import email.parser
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import textwrap
import zipfile
import zlib
from typing import Any

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
ACCEL_PYPROJECT_PATH = REPO_ROOT / "packages" / "fijera-accel" / "pyproject.toml"
CITATION_PATH = REPO_ROOT / "CITATION.cff"
CONDA_META_PATH = REPO_ROOT / "packaging" / "conda-recipe" / "meta.yaml"
NEXTFLOW_CONFIG_PATH = REPO_ROOT / "examples" / "hpc" / "nextflow.config"
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
BUILD_ONEFOLDER_PATH = REPO_ROOT / "packaging" / "build_onefolder.py"
RELEASE_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "release.yml"

_RELEASE_NEEDS = {
    "verify": (),
    "build-dist": ("verify",),
    "build-accel-sdist": ("verify", "build-dist"),
    "build-accel-wheels": ("verify", "build-dist"),
    "build-onefolder": ("verify",),
    "github-release": ("build-dist", "build-accel-sdist", "build-accel-wheels", "build-onefolder"),
    "publish-pypi": ("github-release",),
    "publish-pypi-accel": ("build-accel-sdist", "build-accel-wheels", "github-release"),
}
_RELEASE_OSES = ("ubuntu-latest", "macos-latest", "windows-latest")
_RELEASE_CONDITION = (
    "startsWith(github.ref, 'refs/tags/v') && "
    "!(github.event_name == 'workflow_dispatch' && inputs.dry_run)"
)
_RELEASE_GUARD = "${{ " + _RELEASE_CONDITION + " }}"
_PYPI_GUARD = "${{ " + _RELEASE_CONDITION + " && vars.ENABLE_PYPI_PUBLISH == 'true' }}"
_JOB_GUARDS = {
    "github-release": _RELEASE_GUARD,
    "publish-pypi": _PYPI_GUARD,
    "publish-pypi-accel": _PYPI_GUARD,
}
_ACCEL_ABIS = ("cp310", "cp311", "cp312", "cp313")
_ACCEL_TARGETS = tuple(
    f"{abi}-{platform}"
    for abi in _ACCEL_ABIS
    for platform in ("manylinux_x86_64", "macosx_arm64", "macosx_x86_64", "win_amd64")
)
_CIBW_PATTERN_LIMIT = 1000

REQUIRED_ACCEL_SDIST_FILES = (
    "pyproject.toml",
    "setup.py",
    "MANIFEST.in",
    "LICENSE",
    "src/fijera_accel/__init__.py",
    "src/fijera_accel/_kernels.h",
    "src/fijera_accel/_kernels.c",
    "src/fijera_accel/jpeg_kernel.c",
    "src/fijera_accel/edm_kernel.c",
    "src/fijera_accel/maxfinder_kernel.c",
    "src/fijera_accel/floodfill_kernel.c",
    "src/fijera_accel/binary_kernel.c",
    "src/fijera_accel/composite_kernel.c",
    "src/fijera_accel/filters_kernel.c",
    "src/fijera_accel/transforms_kernel.c",
)

REQUIRED_GOVERNANCE_AND_LICENSE_FILES = (
    "LICENSE",
    "CITATION.cff",
    "licenses/NOTICE.md",
    "licenses/LGPL-3.0.txt",
    "licenses/GPL-3.0.txt",
    "licenses/OFL-1.1.txt",
    "CONTRIBUTING.md",
)

CORE_DISPLAY_FREE_MODULES = (
    "fijera",
    "fijera.api",
    "fijera.ext",
    "fijera.ij1",
    "pyfiji",
    "pyfiji.api",
    "pyfiji.bench_core",
    "pyfiji.ext",
)


def discover_display_free_modules(src_dir: pathlib.Path = SRC_DIR) -> tuple[str, ...]:
    """Discover all public display-free modules under ``src_dir``.

    Covers the core public entry points, ``pyfiji.bench_core``, every
    ``pyfiji.ext.*`` submodule on disk (sorted for determinism, excluding
    ``__init__.py`` and private underscore files), and ``ij``.
    """
    ext_dir = pathlib.Path(src_dir) / "pyfiji" / "ext"
    ext_modules = tuple(
        f"pyfiji.ext.{path.stem}"
        for path in sorted(ext_dir.glob("*.py"))
        if path.stem != "__init__" and not path.stem.startswith("_")
    )
    return (*CORE_DISPLAY_FREE_MODULES, *ext_modules, "ij")


PUBLIC_DISPLAY_FREE_MODULES: tuple[str, ...] = discover_display_free_modules()

#: Extra modules an *installed* artifact must import cleanly (run via `check_display_free_imports`
#: given ``cwd=<temp dir>``). Kept apart from `PUBLIC_DISPLAY_FREE_MODULES`, which dynamically
#: discovers every Layer-B ``pyfiji.ext.*`` module alongside the core display-free surface.
INSTALLED_ARTIFACT_PROBE_MODULES = (
    "fijera",
    "fijera.api",
    "pyfiji",
    "pyfiji.api",
    "ij",
)


def _ensure_src_on_path() -> None:
    src_str = str(SRC_DIR)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)


def _subprocess_env(*, clear_pythonpath: bool = False) -> dict[str, str]:
    """Environment for probe subprocesses.

    By default ``src/`` is put on ``PYTHONPATH`` (checkout checks). ``clear_pythonpath=True``
    removes ``PYTHONPATH`` instead, so an installed wheel or bundle is probed without
    source-tree leakage.
    """
    env = os.environ.copy()
    if clear_pythonpath:
        env.pop("PYTHONPATH", None)
        return env
    src_str = str(SRC_DIR)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def run_isolated_probe(
    code: str,
    *,
    cwd: pathlib.Path,
    python: str | None = None,
    timeout: int = 60,
) -> subprocess.CompletedProcess[str]:
    """Run ``code`` with ``PYTHONPATH`` cleared from ``cwd`` (a non-checkout temp dir).

    For verifying an installed wheel / artifact: neither ``src/`` nor the checkout root is
    importable by accident.
    """
    return subprocess.run(
        [python or sys.executable, "-c", code],
        cwd=str(cwd),
        env=_subprocess_env(clear_pythonpath=True),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _load_build_onefolder() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_pyfiji_build_onefolder", BUILD_ONEFOLDER_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {BUILD_ONEFOLDER_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _extract_nextflow_manifest_version(text: str) -> str | None:
    """Extract ``manifest { version = '...' }`` or ``manifest.version = '...'`` from Nextflow config.

    Quote- and comment-aware: ignores ``//`` and ``/* ... */`` comments outside string
    literals, handles nested ``{ ... }`` closures inside ``manifest { ... }``, ignores
    ``version = ...`` inside unrelated blocks (such as ``params { ... }``) or nested
    sub-blocks, and requires matching quote delimiters.
    """
    n = len(text)
    i = 0
    depth = 0
    manifest_depth: int | None = None
    segments: list[tuple[bool, str]] = []
    buf: list[str] = []
    # Track last identifier token seen at depth 0 to detect `manifest {`
    prev_ident = ""
    prev_ident_at_top = False

    def _flush(is_manifest: bool) -> None:
        if buf:
            segments.append((is_manifest, "".join(buf)))
            buf.clear()

    def _emit_to_active(ch: str) -> None:
        if (manifest_depth is not None and depth == manifest_depth) or depth == 0:
            buf.append(ch)

    while i < n:
        ch = text[i]

        # Line comment: // ...
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue

        # Block comment: /* ... */
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                if text[i] == "\n":
                    _emit_to_active("\n")
                i += 1
            i = min(n, i + 2)
            _emit_to_active(" ")
            continue

        # String literals: ''', """, ', "
        if ch in ("'", '"'):
            triple = text[i : i + 3] == ch * 3
            quote = ch * 3 if triple else ch
            start = i
            i += len(quote)
            while i < n:
                if not triple and text[i] in ("\r", "\n"):
                    break
                if not triple and text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i : i + len(quote)] == quote:
                    i += len(quote)
                    break
                i += 1
            lit = text[start:i]
            if (manifest_depth is not None and depth == manifest_depth) or depth == 0:
                buf.append(lit)
            prev_ident = ""
            prev_ident_at_top = False
            continue

        if ch == "{":
            if depth == 0 and prev_ident_at_top and prev_ident == "manifest":
                _flush(False)
                depth += 1
                manifest_depth = depth
                buf.append("\n")
            else:
                depth += 1
                _emit_to_active(" ")
            prev_ident = ""
            prev_ident_at_top = False
            i += 1
            continue

        if ch == "}":
            if manifest_depth is not None and depth == manifest_depth:
                buf.append("\n")
                _flush(True)
                manifest_depth = None
            depth = max(0, depth - 1)
            prev_ident = ""
            prev_ident_at_top = False
            i += 1
            continue

        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            ident = text[i:j]
            preceded_by_dot = i > 0 and text[i - 1] == "."
            if depth == 0 and not preceded_by_dot:
                prev_ident = ident
                prev_ident_at_top = True
            else:
                prev_ident = ""
                prev_ident_at_top = False
            if (manifest_depth is not None and depth == manifest_depth) or depth == 0:
                buf.append(ident)
            i = j
            continue

        if not ch.isspace():
            prev_ident = ""
            prev_ident_at_top = False
        _emit_to_active(ch)
        i += 1

    _flush(manifest_depth is not None)

    block_re = re.compile(
        r"""(?:^|[;\r\n])[ \t]*version[ \t]*=[ \t]*(?P<q>['"])(?P<v>[^'"\r\n]+)(?P=q)[ \t]*(?=$|[;\r\n])"""
    )
    dotted_re = re.compile(
        r"""(?:^|[;\r\n])[ \t]*manifest[ \t]*\.[ \t]*version[ \t]*=[ \t]*(?P<q>['"])(?P<v>[^'"\r\n]+)(?P=q)[ \t]*(?=$|[;\r\n])"""
    )
    found: str | None = None
    for is_manifest, seg in segments:
        pattern = block_re if is_manifest else dotted_re
        for match in pattern.finditer(seg):
            found = match.group("v").strip()

    return found or None


def _extract_changelog_release_versions(text: str) -> list[str]:
    """Return Keep-a-Changelog ``## [<version>]`` headings in order, skipping ``[Unreleased]`` and code fences."""
    versions: list[str] = []
    in_fence_char = ""
    in_fence_len = 0
    for line in text.splitlines():
        stripped_left = line.lstrip(" ")
        leading_spaces = len(line) - len(stripped_left)
        if leading_spaces <= 3 and stripped_left.startswith(("```", "~~~")):
            fence_char = stripped_left[0]
            fence_len = len(stripped_left) - len(stripped_left.lstrip(fence_char))
            rest = stripped_left[fence_len:].strip()
            if not in_fence_char:
                in_fence_char = fence_char
                in_fence_len = fence_len
                continue
            if fence_char == in_fence_char and fence_len >= in_fence_len and not rest:
                in_fence_char = ""
                in_fence_len = 0
                continue
        if in_fence_char:
            continue
        match = re.match(r"^##\s+\[([^\]]+)\](?:\s|$)", line)
        if match:
            label = match.group(1).strip()
            if label and label.lower() != "unreleased":
                versions.append(label)
    return versions


def check_version_consistency() -> tuple[list[str], str]:
    """Verify version matches across pyproject.toml, packages, CITATION.cff, conda, nextflow.config, and CHANGELOG.md."""
    _ensure_src_on_path()
    errors: list[str] = []
    if not PYPROJECT_PATH.is_file():
        return [f"missing {PYPROJECT_PATH.relative_to(REPO_ROOT).as_posix()}"], ""

    data = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))
    project = data.get("project", {})
    pyproject_name = project.get("name")
    pyproject_version = project.get("version")

    import fijera
    import pyfiji

    fijera_version = getattr(fijera, "__version__", None)
    pkg_version = getattr(pyfiji, "__version__", None)
    if pyproject_name != "fijera":
        errors.append(
            f"unexpected project.name: pyproject.toml={pyproject_name!r}, expected 'fijera'"
        )
    if not pyproject_version or not pkg_version or not fijera_version:
        errors.append(
            f"missing version string: pyproject.toml={pyproject_version!r}, "
            f"fijera.__version__={fijera_version!r}, pyfiji.__version__={pkg_version!r}"
        )
    elif pyproject_version != pkg_version or fijera_version != pkg_version:
        errors.append(
            f"version mismatch: pyproject.toml={pyproject_version!r}, "
            f"fijera.__version__={fijera_version!r}, pyfiji.__version__={pkg_version!r}"
        )

    expected_ver = str(pyproject_version or pkg_version or "")
    if CITATION_PATH.is_file():
        cff_text = CITATION_PATH.read_text(encoding="utf-8")
        cff_match = re.search(r'(?m)^version:\s*["\']?([^"\'\r\n#]+?)["\']?\s*$', cff_text)
        cff_version = cff_match.group(1).strip() if cff_match else None
        if not cff_version:
            errors.append("CITATION.cff missing version field")
        elif expected_ver and cff_version != expected_ver:
            errors.append(
                f"version mismatch: CITATION.cff={cff_version!r}, pyproject.toml={expected_ver!r}"
            )
    else:
        errors.append("missing CITATION.cff")

    if CONDA_META_PATH.is_file():
        meta_text = CONDA_META_PATH.read_text(encoding="utf-8")
        meta_match = re.search(
            r'(?m)^\{%\s*set\s+version\s*=\s*["\']([^"\']+)["\']\s*%\}\s*$', meta_text
        )
        conda_version = meta_match.group(1).strip() if meta_match else None
        if not conda_version:
            errors.append("packaging/conda-recipe/meta.yaml missing `set version` macro")
        elif expected_ver and conda_version != expected_ver:
            errors.append(
                f"version mismatch: conda-recipe/meta.yaml={conda_version!r}, "
                f"pyproject.toml={expected_ver!r}"
            )
    else:
        errors.append("missing packaging/conda-recipe/meta.yaml")

    if NEXTFLOW_CONFIG_PATH.is_file():
        nf_text = NEXTFLOW_CONFIG_PATH.read_text(encoding="utf-8")
        nf_version = _extract_nextflow_manifest_version(nf_text)
        if not nf_version:
            errors.append("examples/hpc/nextflow.config missing manifest version field")
        elif expected_ver and nf_version != expected_ver:
            errors.append(
                f"version mismatch: examples/hpc/nextflow.config={nf_version!r}, "
                f"pyproject.toml={expected_ver!r}"
            )
    else:
        errors.append("missing examples/hpc/nextflow.config")

    if CHANGELOG_PATH.is_file():
        cl_text = CHANGELOG_PATH.read_text(encoding="utf-8")
        if expected_ver:
            cl_versions = _extract_changelog_release_versions(cl_text)
            if expected_ver not in cl_versions:
                errors.append(
                    f"CHANGELOG.md missing release heading `## [{expected_ver}]`"
                )
            elif cl_versions[0] != expected_ver:
                errors.append(
                    f"version mismatch: CHANGELOG.md latest release={cl_versions[0]!r}, "
                    f"pyproject.toml={expected_ver!r}"
                )
    else:
        errors.append("missing CHANGELOG.md")

    return errors, str(pkg_version or "")


def check_governance_and_licenses() -> list[str]:
    """Verify required top-level governance and license notice files exist."""
    errors: list[str] = []
    for rel in REQUIRED_GOVERNANCE_AND_LICENSE_FILES:
        path = REPO_ROOT / rel
        if not path.is_file():
            errors.append(f"missing required file: {rel}")
        elif path.stat().st_size == 0:
            errors.append(f"required file is empty: {rel}")
    return errors


def check_onefolder_prereqs(build_onefolder: Any) -> list[str]:
    """Verify packaging/build_onefolder.py prerequisites without requiring PyInstaller."""
    return list(build_onefolder.check_prerequisites(require_pyinstaller=False))


_WORKFLOW_QUOTED = r"""(?:'(?:[^']|'')*'|"(?:[^"\\]|\\.)*")"""


def _workflow_flow_fields(block: str) -> dict[str, str]:
    """Read a flow mapping, retaining nested collections for the next level."""
    try:
        mapping = json.loads(block)
    except json.JSONDecodeError:
        pass
    else:
        return {
            key: value if isinstance(value, str) else json.dumps(value)
            for key, value in mapping.items()
        }

    # YAML also allows bare keys and single quotes. Skip quoted scalars whole,
    # and split only at commas outside nested mappings and sequences.
    body = block[1:-1] + ","
    fields = {}
    start = depth = 0
    for token in re.finditer(_WORKFLOW_QUOTED + r"|[][{},]", body):
        if token[0] in "[{":
            depth += 1
        elif token[0] in "]}":
            depth -= 1
        elif token[0] == "," and depth == 0:
            key, separator, value = body[start:token.start()].partition(":")
            if separator:
                fields[key.strip().strip("\"'")] = value.strip().strip("\"'")
            start = token.end()
    return fields


def _workflow_fields(block: str) -> dict[str, str]:
    """Read one mapping level, preserving relative indentation in nested blocks."""
    trimmed = block.strip()
    if trimmed.startswith("{") and trimmed.endswith("}"):
        return _workflow_flow_fields(trimmed)

    lines = [line for line in block.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        return {}
    indent = len(lines[0]) - len(lines[0].lstrip(" "))
    child_prefix = " " * (indent + 1)
    fields = {}
    i = 0
    while i < len(lines):
        match = re.fullmatch(r"""(['"]?)([\w-]+)\1 *: *(.*)""", lines[i][indent:])
        i += 1
        if not match:
            continue
        _, key, value = match.groups()
        first = i
        while i < len(lines) and lines[i].startswith(child_prefix):
            i += 1
        if i == first:
            fields[key] = value.strip().strip("\"'")
        else:
            child_indent = len(lines[first]) - len(lines[first].lstrip(" "))
            children = "\n".join(line[child_indent:] for line in lines[first:i])
            fields[key] = value + "\n" + children if value.startswith("{") else children
    return fields


def _workflow_items(value: str) -> set[str]:
    """Read scalar, inline list, and block list forms of needs and matrix.os."""
    if value.startswith("[") and value.endswith("]"):
        items = value[1:-1].split(",")
    else:
        items = [line.removeprefix("- ") for line in value.splitlines()]
    return {item.strip().strip("\"'") for item in items}


def _checks_release_runs(step: dict[str, str]) -> bool:
    """Check both workflows against the tag SHA in the same verification step."""
    if step.get("if") not in (None, _RELEASE_GUARD):
        return False
    env = _workflow_fields(step.get("env", ""))
    run = step.get("run", "")
    return env.get("TAG_SHA") == "${{ github.sha }}" and all(part in run for part in (
        "for workflow in ci.yml ij-conformance.yml; do",
        'gh api "repos/${GITHUB_REPOSITORY}/actions/workflows/${workflow}/runs?head_sha=${TAG_SHA}',
        'select(.event == "push" or .event == "workflow_dispatch")',
        r'"\(.head_sha) \(.status) \(.conclusion)"',
        'if [[ "$run" != "$TAG_SHA completed success" ]]; then',
        "exit 1",
    ))


def _blocking_steps(block: str) -> list[dict[str, str]]:
    """Only steps whose failures fail the job can establish a release gate."""
    steps = []
    for item in re.split(r"(?m)^- ", block)[1:]:
        step = _workflow_fields(textwrap.dedent("  " + item))
        if step.get("continue-on-error", "false") == "false":
            steps.append(step)
    return steps


def _script_lines(script: str) -> str:
    """Join shell continuations and keep command boundaries across nested blocks."""
    script = re.sub(r" *\\\n *", " ", script)
    return "\n" + "\n".join(line.strip() for line in script.splitlines()) + "\n"


def _cibw_brace_range(expression: str) -> list[str]:
    """Expand an inclusive shell range without materializing an oversized sequence."""
    match = re.fullmatch(
        r"(-?[0-9]+|[a-zA-Z])\.\.(-?[0-9]+|[a-zA-Z])(?:\.\.(-?[0-9]+))?", expression,
    )
    if not match or match[1].isalpha() != match[2].isalpha():
        raise ValueError("unsupported brace expression")
    first, last, stride = match.groups()
    letters = first.isalpha()
    start, stop = (ord(first), ord(last)) if letters else (int(first), int(last))
    step = abs(int(stride or 1)) or 1
    if abs(stop - start) // step >= _CIBW_PATTERN_LIMIT:
        raise ValueError("too many brace expansions")
    direction = 1 if start <= stop else -1
    values = range(start, stop + direction, direction * step)
    if letters:
        return [chr(value) for value in values]
    padded = any(re.match(r"-?0[0-9]", part) for part in (first, last))
    width = max(len(first), len(last)) if padded else 0
    return [str(value).zfill(width) for value in values]


def _expand_cibw_braces(pattern: str) -> list[str]:
    """Expand one cibuildwheel selector, bounding nesting and each Cartesian product."""
    if len(pattern) > 1024:
        raise ValueError("selector too long")
    tokens = iter(re.findall(r"[^,{}]+|[,{}]", pattern))

    def expand(depth: int) -> list[str]:
        if depth > 32:
            raise ValueError("brace nesting too deep")
        alternatives: list[str] = []
        prefixes = [""]
        for token in tokens:
            if token == "}":
                if not depth:
                    raise ValueError("unmatched closing brace")
                if not alternatives and len(prefixes) == 1:
                    return _cibw_brace_range(prefixes[0])
                return alternatives + prefixes
            if token == "," and depth:
                # Only a comma in this group ends an alternative.
                alternatives.extend(prefixes)
                prefixes = [""]
                if len(alternatives) >= _CIBW_PATTERN_LIMIT:
                    raise ValueError("too many brace expansions")
                continue
            parts = expand(depth + 1) if token == "{" else [token]
            if len(alternatives) + len(prefixes) * len(parts) > _CIBW_PATTERN_LIMIT:
                raise ValueError("too many brace expansions")
            prefixes = [prefix + part for prefix in prefixes for part in parts]
        if depth:
            raise ValueError("unmatched opening brace")
        return prefixes

    return expand(0)


def _accel_wheel_env_errors(env: dict[str, str]) -> list[str]:
    """Check cibuildwheel's build and test selection for every release target."""
    errors: list[str] = []

    def patterns(key: str) -> list[str]:
        expanded: list[str] = []
        for token in env.get(key, "").split():
            try:
                expanded.extend(_expand_cibw_braces(token.strip("\"'")))
                if len(expanded) > _CIBW_PATTERN_LIMIT:
                    raise ValueError("too many selectors")
            except ValueError as exc:
                errors.append(f"{key} invalid selector {token[:80]!r}: {exc}")
                break
        return expanded

    targets = patterns("CIBW_BUILD")
    for abi in _ACCEL_ABIS:
        if f"{abi}-*" not in targets:
            errors.append(f"CIBW_BUILD missing {abi}-*")

    # Platform-specific options override CIBW_ARCHS. Each release runner is 64-bit.
    for platform, required in (
        ("LINUX", ("x86_64",)),
        ("MACOS", ("arm64", "x86_64")),
        ("WINDOWS", ("AMD64",)),
    ):
        key = f"CIBW_ARCHS_{platform}"
        if key not in env:
            key = "CIBW_ARCHS"
        archs = set(re.split(r"[\s,]+", env.get(key, "auto")))
        if not archs.intersection({"auto", "auto64", "native", "all"}):
            for arch in required:
                if arch not in archs:
                    errors.append(f"{key} missing {arch} for {platform}")

    # Installing pytest or mentioning it in an echo does not run the wheel tests.
    if not re.search(
        r"(?:^|&&)\s*(?:python\s+(?:-I\s+)?-m\s+)?(?:pytest|verify_accel_wheel)(?:\s|$)",
        env.get("CIBW_TEST_COMMAND", ""),
    ):
        errors.append("CIBW_TEST_COMMAND must run pytest or verify_accel_wheel")

    for key in ("CIBW_SKIP", "CIBW_TEST_SKIP"):
        for pattern in patterns(key):
            for target in _ACCEL_TARGETS:
                if fnmatch.fnmatchcase(target, pattern):
                    errors.append(f"{key} {pattern} excludes required target {target}")
    return errors


def _release_job_errors(name: str, block: str, *, workflow_env: dict[str, str]) -> list[str]:
    """Check job configuration and executable steps separately from labels and comments."""
    job = _workflow_fields(block)
    permissions = _workflow_fields(job.get("permissions", ""))
    steps = _blocking_steps(job.get("steps", ""))
    scripts = [_script_lines(step["run"]) for step in steps if "run" in step and "if" not in step]
    errors: list[str] = []

    def require_commands(*required: str) -> None:
        for command in required:
            if not any(f"\n{command}\n" in script for script in scripts):
                errors.append(f"missing command {command!r}")

    def require_action(action: str) -> dict[str, str] | None:
        for step in steps:
            if "if" not in step and step.get("uses", "").startswith(f"{action}@"):
                return step
        errors.append(f"missing unconditional, blocking {action} action")
        return None

    if job.get("continue-on-error", "false") != "false":
        errors.append("job must fail on errors")

    # Only publishing jobs have tag/dry-run guards. Reject duplicate conditions
    # too, even if the last one would overwrite an earlier "if: false".
    guard = _JOB_GUARDS.get(name)
    if guard is None:
        if "if" in job:
            errors.append("job-level if is not allowed")
    elif job.get("if") != guard or len(re.findall(r"""(?m)^['"]?if['"]? *:""", block)) != 1:
        errors.append(f"expected job-level if: {guard}")

    needs = _workflow_items(job.get("needs", ""))
    for dependency in _RELEASE_NEEDS[name]:
        if dependency not in needs:
            errors.append(f"missing needs entry {dependency}")

    if name in ("build-accel-wheels", "build-onefolder"):
        strategy = _workflow_fields(job.get("strategy", ""))
        if strategy.get("fail-fast") != "false":
            errors.append("matrix strategy must set fail-fast: false")
        matrix = _workflow_fields(strategy.get("matrix", ""))
        systems = _workflow_items(matrix.get("os", ""))
        if matrix.get("exclude") not in (None, "[]"):
            errors.append("cannot guarantee all three operating systems with matrix exclusions")
        if job.get("runs-on") != "${{ matrix.os }}":
            errors.append("expected runs-on to use matrix.os")
        for system in _RELEASE_OSES:
            if system not in systems:
                errors.append(f"matrix.os missing {system}")

    if name == "verify":
        require_commands("python packaging/release_check.py")
        if permissions.get("actions") != "read":
            errors.append("missing actions: read permission")
        if not any(_checks_release_runs(step) for step in steps):
            errors.append("missing same-commit push/dispatch success check for ci.yml and ij-conformance.yml")
    elif name == "build-dist":
        require_commands(
            "python packaging/release_check.py --artifacts-only --wheel dist/fijera-*.whl --sdist dist/fijera-*.tar.gz",
            "twine check dist/*",
        )
    elif name == "build-accel-sdist":
        require_commands(
            "python -m build --sdist packages/fijera-accel --outdir dist-accel-sdist",
            "python packaging/release_check.py --artifacts-only --accel-sdist dist-accel-sdist/fijera_accel-*.tar.gz",
            'venv/bin/python -m pip install --no-binary fijera-accel --no-cache-dir '
            '"${GITHUB_WORKSPACE}"/dist-accel-sdist/fijera_accel-*.tar.gz',
            'venv/bin/python -I -m pytest -q "${GITHUB_WORKSPACE}/tests/test_fijera_accel.py" -p no:cacheprovider',
        )
    elif name == "build-accel-wheels":
        builder = require_action("pypa/cibuildwheel")
        if builder is not None:
            job_env = _workflow_fields(job.get("env", ""))
            step_env = _workflow_fields(builder.get("env", ""))
            errors.extend(_accel_wheel_env_errors({**workflow_env, **job_env, **step_env}))
        require_commands(
            "for wheel in dist-accel-wheels/*.whl; do\n"
            'python packaging/release_check.py --artifacts-only --accel-wheel "$wheel"\n'
            "done",
            'case "$RUNNER_OS/$RUNNER_ARCH" in',
            "Linux/X64) platform='manylinux*_x86_64' ;;",
            "macOS/ARM64) platform='macosx_*_arm64' ;;",
            "macOS/X64) platform='macosx_*_x86_64' ;;",
            "Windows/X64) platform='win_amd64' ;;",
            f"for abi in {' '.join(_ACCEL_ABIS)}; do\n"
            'if ! compgen -G "dist-accel-wheels/fijera_accel-*-${abi}-${abi}-${platform}.whl"; then',
            "exit 1\nfi\ndone",
        )
    elif name == "build-onefolder":
        require_commands(
            "python packaging/build_onefolder.py",
            "python packaging/release_check.py --artifacts-only --dist dist",
            'manifest, = pathlib.Path("dist/fijera").rglob("LGPL-SOURCE-MANIFEST.txt")',
        )
        if not any("\nif archived != manifest.read_bytes():\nraise SystemExit(" in run for run in scripts):
            errors.append("must fail if the archived LGPL source manifest differs")
    elif name == "github-release":
        require_commands(
            "sha256sum -- * > SHA256SUMS.txt",
            'gh release create "$TAG" release-upload/* --verify-tag --generate-notes '
            '--notes-file "$RUNNER_TEMP/release-body.md"',
        )
    elif name in ("publish-pypi", "publish-pypi-accel"):
        if permissions.get("id-token") != "write":
            errors.append("missing id-token: write permission")
        environment = name.removeprefix("publish-")
        if job.get("environment") != environment:
            errors.append(f"expected environment: {environment}")
        publisher = require_action("pypa/gh-action-pypi-publish")
        if publisher is not None:
            # Only assume the action's default when there is no input block.
            fields = _workflow_fields(publisher["with"]) if "with" in publisher else {}
            directory = fields.get("packages-dir", "dist/" if "with" not in publisher else "")
            expected = "dist/" if name == "publish-pypi" else "dist-accel/"
            if directory != expected:
                errors.append(f"expected PyPI publish packages-dir: {expected}")
            skip_existing = fields.get("skip-existing", "").strip().lower()
            if name == "publish-pypi-accel" and skip_existing != "true":
                errors.append("expected publish-pypi-accel to set skip-existing: true")
            elif name == "publish-pypi" and skip_existing == "true":
                errors.append("core publish-pypi must not set skip-existing: true")
    return errors


def check_release_workflow(workflow_path: pathlib.Path | None = None) -> list[str]:
    """Verify the release job graph, build matrices, artifact checks, and permissions."""
    path = RELEASE_WORKFLOW_PATH if workflow_path is None else pathlib.Path(workflow_path)
    try:
        rel = path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel = str(path)

    if not path.is_file():
        return [f"missing release workflow: {rel}"]

    raw = path.read_bytes()
    if not raw:
        return [f"release workflow is empty: {rel}"]

    errors: list[str] = []
    if b"\r\n" in raw:
        errors.append(f"{rel} must use LF line endings")

    text = raw.decode("utf-8", errors="replace")
    if "\t" in text:
        errors.append(f"{rel} contains tab indentation")

    # Keep literal hashes in quoted values, including inline env mappings.
    lines = (re.sub(rf"({_WORKFLOW_QUOTED})| +#.*", r"\1", line).rstrip() for line in text.splitlines())
    workflow = _workflow_fields("\n".join(lines))
    workflow_env = _workflow_fields(workflow.get("env", ""))
    jobs = _workflow_fields(workflow.get("jobs", ""))
    for name in _RELEASE_NEEDS:
        if name not in jobs:
            errors.append(f"{rel} missing release job {name}")
            continue
        job_errors = _release_job_errors(name, jobs[name], workflow_env=workflow_env)
        errors.extend(f"{rel} {name}: {error}" for error in job_errors)

    return errors


def check_display_free_imports(
    modules: tuple[str, ...] = PUBLIC_DISPLAY_FREE_MODULES,
    *,
    cwd: pathlib.Path | None = None,
) -> list[str]:
    """Verify public modules import cleanly in a fresh subprocess without PySide6.

    The default probes ``modules`` against ``src/`` from the checkout. With ``cwd`` given
    (a non-checkout temp dir) it probes an installed artifact: ``PYTHONPATH`` is cleared and
    nothing from ``src/`` is injected.
    """
    probe = (
        "import importlib, sys\n"
        f"mods = {tuple(modules)!r}\n"
        "for m in mods:\n"
        "    importlib.import_module(m)\n"
        "qt = sorted(m for m in sys.modules if m.startswith('PySide6'))\n"
        "if qt:\n"
        "    print('unexpected PySide6 imports: ' + ', '.join(qt), file=sys.stderr)\n"
        "    raise SystemExit(2)\n"
    )
    if cwd is not None:
        proc = run_isolated_probe(probe, cwd=cwd, timeout=30)
    else:
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            env=_subprocess_env(),
            capture_output=True,
            text=True,
            timeout=30,
        )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        return [f"display-free import probe failed: {detail}"]
    return []


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _is_size(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def verify_accel_sdist(sdist_path: pathlib.Path) -> list[str]:
    """Check the companion source tree without extracting or executing its build script."""
    sdist = pathlib.Path(sdist_path)
    if not sdist.is_file():
        return [f"missing accelerator sdist file: {sdist}"]
    if not sdist.name.endswith(".tar.gz"):
        return [f"expected a .tar.gz accelerator sdist: {sdist}"]

    errors: list[str] = []
    files: set[str] = set()
    root: str | None = None
    try:
        with tarfile.open(sdist, "r:gz") as archive:
            for member in archive:
                path = pathlib.PurePosixPath(member.name)
                if not path.parts:
                    continue
                if root is None:
                    root = path.parts[0]
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or "\\" in member.name
                    or path.parts[0] != root
                    or not (member.isfile() or member.isdir())
                ):
                    errors.append(f"invalid accelerator sdist entry: {member.name}")
                elif (
                    {".scratch", ".codex", "AGENTS.md", "hel1.tif"}.intersection(path.parts)
                    or path.suffix.lower() in {".pyd", ".so", ".o"}
                ):
                    errors.append(f"accelerator sdist contains excluded entry: {member.name}")
                elif member.isfile():
                    files.add("/".join(path.parts[1:]))
    except (tarfile.TarError, OSError, EOFError, zlib.error) as exc:
        return [f"invalid accelerator sdist archive {sdist}: {exc}"]

    for name in REQUIRED_ACCEL_SDIST_FILES:
        if name not in files:
            errors.append(f"accelerator sdist missing required entry: {name}")
    return errors


def verify_accel_wheel(wheel_path: pathlib.Path) -> list[str]:
    """Verify a built native accelerator wheel against the companion project."""
    wheel = pathlib.Path(wheel_path)
    if not wheel.is_file():
        return [f"missing accelerator wheel file: {wheel}"]

    project = tomllib.loads(ACCEL_PYPROJECT_PATH.read_text(encoding="utf-8"))["project"]
    errors: list[str] = []
    try:
        with zipfile.ZipFile(wheel) as archive:
            files = {item.filename: item for item in archive.infolist() if not item.is_dir()}
            if "fijera_accel/__init__.py" not in files:
                errors.append("accelerator wheel missing fijera_accel/__init__.py")
            if not any(
                re.fullmatch(r"fijera_accel/_kernels(?:\.[^/]+)?\.(so|pyd)", name)
                and item.file_size > 0
                for name, item in files.items()
            ):
                errors.append("accelerator wheel missing compiled fijera_accel/_kernels extension")
            for name in sorted(files):
                if pathlib.PurePosixPath(name).suffix.lower() in {".c", ".h"}:
                    errors.append(f"accelerator wheel contains source file: {name}")

            metadata_entries = [name for name in files if name.endswith(".dist-info/METADATA")]
            if len(metadata_entries) != 1:
                errors.append("accelerator wheel must contain exactly one *.dist-info/METADATA")
                return errors

            (metadata,) = metadata_entries
            headers = email.parser.BytesParser().parsebytes(
                archive.read(metadata), headersonly=True
            )
            for header, expected in (
                ("Name", project["name"]),
                ("Version", project["version"]),
                ("License-Expression", project["license"]),
            ):
                if headers.get(header) != expected:
                    errors.append(
                        f"{metadata} {header}={headers.get(header)!r}, expected {expected!r}"
                    )
            dist_info = metadata.removesuffix("METADATA")
            for license_file in project["license-files"]:
                if license_file not in (headers.get_all("License-File") or []):
                    errors.append(f"{metadata} missing License-File: {license_file}")
                bundled = f"{dist_info}licenses/{license_file}"
                if bundled not in files or files[bundled].file_size == 0:
                    errors.append(f"accelerator wheel missing license file: {bundled}")
    except (zipfile.BadZipFile, OSError) as exc:
        return [f"invalid accelerator wheel zip archive {wheel}: {exc}"]

    return errors


def validate_info_payload(payload: object, expected_version: str) -> list[str]:
    """Validate the ``--info --json`` payload; return a list of problems (empty when valid)."""
    if not isinstance(payload, dict):
        return [f"--info --json payload is not an object: {type(payload).__name__}"]
    errors: list[str] = []
    for key in ("fijera_version", "pyfiji_version"):
        if payload.get(key) != expected_version:
            errors.append(
                f"--info {key} is {payload.get(key)!r}, expected {expected_version!r}"
            )

    theme = payload.get("theme")
    if not isinstance(theme, dict):
        errors.append(f"--info theme is not an object: {theme!r}")
    else:
        if theme.get("mode") not in ("light", "dark", "system"):
            errors.append(f"--info theme.mode invalid: {theme.get('mode')!r}")
        if not _is_nonempty_str(theme.get("source")):
            errors.append(f"--info theme.source invalid: {theme.get('source')!r}")

    crash = payload.get("crash_log")
    if not isinstance(crash, dict):
        errors.append(f"--info crash_log is not an object: {crash!r}")
    else:
        for key in ("path", "native_path"):
            if not _is_nonempty_str(crash.get(key)):
                errors.append(f"--info crash_log.{key} invalid: {crash.get(key)!r}")
        for key in ("exists", "native_exists"):
            if not isinstance(crash.get(key), bool):
                errors.append(f"--info crash_log.{key} is not a bool: {crash.get(key)!r}")
        for key in ("size_bytes", "native_size_bytes"):
            if not _is_size(crash.get(key)):
                errors.append(
                    f"--info crash_log.{key} is not a non-negative int: {crash.get(key)!r}"
                )

    acceleration = payload.get("acceleration")
    if not isinstance(acceleration, dict):
        errors.append(f"--info acceleration is not an object: {acceleration!r}")
    else:
        for key in (
            "native_installed",
            "native_compatible",
            "native_disabled_by_env",
            "native_enabled",
            "native_partial_legacy",
            "macro_jit_disabled_by_env",
            "macro_jit_enabled",
        ):
            if not isinstance(acceleration.get(key), bool):
                errors.append(f"--info acceleration.{key} is not a bool: {acceleration.get(key)!r}")
        mode = acceleration.get("native_mode")
        if mode not in ("full", "legacy_partial", "disabled", "incompatible", "unavailable"):
            errors.append(f"--info acceleration.native_mode invalid: {mode!r}")
        else:
            for flag, active_mode in (
                ("native_enabled", "full"),
                ("native_partial_legacy", "legacy_partial"),
            ):
                if acceleration.get(flag) != (mode == active_mode):
                    errors.append(f"--info acceleration.{flag} inconsistent with native_mode={mode!r}")
        for key, is_valid in (("native_version", _is_nonempty_str), ("native_api_version", _is_size)):
            if key not in acceleration or (
                acceleration[key] is not None and not is_valid(acceleration[key])
            ):
                errors.append(f"--info acceleration.{key} invalid: {acceleration.get(key)!r}")
    return errors


def check_cli_smoke(expected_version: str) -> list[str]:
    """Run headless CLI smoke checks (`--version`, `--batch --eval`, and `--info --json`).

    ``--info --json`` must exit 0 and print a payload that `validate_info_payload` accepts
    (versions, ``theme`` and ``crash_log``).
    """
    errors: list[str] = []
    env = _subprocess_env()

    for mod_name, expected_banner in (
        ("fijera", f"Fijera {expected_version}"),
        ("pyfiji", f"PyFiji {expected_version}"),
    ):
        ver_proc = subprocess.run(
            [sys.executable, "-m", mod_name, "--version"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if ver_proc.returncode != 0:
            errors.append(
                f"`python -m {mod_name} --version` exited {ver_proc.returncode}: "
                f"{ver_proc.stderr.strip()}"
            )
        elif ver_proc.stdout.strip() != expected_banner:
            errors.append(
                f"`python -m {mod_name} --version` printed {ver_proc.stdout.strip()!r}, "
                f"expected {expected_banner!r}"
            )

    batch_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "fijera",
            "--no-prefs",
            "--batch",
            "--eval",
            "print(1+2);",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if batch_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --batch --eval 'print(1+2);'` exited "
            f"{batch_proc.returncode}: {batch_proc.stderr.strip()}"
        )
    elif "3" not in [line.strip() for line in batch_proc.stdout.splitlines()]:
        errors.append(
            f"`--batch --eval` output did not contain '3': stdout={batch_proc.stdout!r}"
        )

    info_proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--info", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if info_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --info --json` exited "
            f"{info_proc.returncode}: {info_proc.stderr.strip()}"
        )
    else:
        try:
            payload = json.loads(info_proc.stdout)
        except json.JSONDecodeError as exc:
            errors.append(f"`--info --json` stdout is not valid JSON: {exc}")
        else:
            errors.extend(validate_info_payload(payload, expected_version))

    cite_proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--cite", "bibtex"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if cite_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --cite bibtex` exited "
            f"{cite_proc.returncode}: {cite_proc.stderr.strip()}"
        )
    elif expected_version and expected_version not in cite_proc.stdout:
        errors.append(
            f"`--cite bibtex` output did not contain version {expected_version!r}: "
            f"stdout={cite_proc.stdout!r}"
        )

    return errors


def run_release_checks(
    *,
    wheel_path: pathlib.Path | None = None,
    sdist_path: pathlib.Path | None = None,
    accel_wheel_path: pathlib.Path | None = None,
    accel_sdist_path: pathlib.Path | None = None,
    dist_path: pathlib.Path | None = None,
    artifacts_only: bool = False,
) -> tuple[list[tuple[str, bool, str]], list[str]]:
    """Check the checkout (unless skipped) and each supplied distribution artifact."""
    if not artifacts_only or any((wheel_path, sdist_path, dist_path)):
        build_onefolder = _load_build_onefolder()
    summary: list[tuple[str, bool, str]] = []
    all_errors: list[str] = []

    def _record(label: str, errs: list[str], ok_detail: str) -> None:
        if errs:
            summary.append((label, False, "; ".join(errs)))
            all_errors.extend(f"[{label}] {e}" for e in errs)
        else:
            summary.append((label, True, ok_detail))

    if not artifacts_only:
        ver_errs, version = check_version_consistency()
        _record(
            "version",
            ver_errs,
            (
                f"{version} (pyproject.toml == fijera.__version__ == pyfiji.__version__, "
                "CITATION.cff, conda, nextflow.config, CHANGELOG.md)"
            ),
        )

        gov_errs = check_governance_and_licenses()
        _record(
            "licenses & governance",
            gov_errs,
            f"{len(REQUIRED_GOVERNANCE_AND_LICENSE_FILES)} required files present",
        )

        prereq_errs = check_onefolder_prereqs(build_onefolder)
        _record(
            "one-folder prerequisites",
            prereq_errs,
            "packaging/fijera.spec and packaging paths valid",
        )

        wf_errs = check_release_workflow()
        _record(
            "release workflow",
            wf_errs,
            ".github/workflows/release.yml verified (CI, conformance, builds, checksums, publishing)",
        )

        import_errs = check_display_free_imports()
        _record(
            "display-free imports",
            import_errs,
            f"{len(PUBLIC_DISPLAY_FREE_MODULES)} public modules imported without PySide6",
        )

        cli_errs = check_cli_smoke(version)
        _record(
            "cli smoke",
            cli_errs,
            f"--version ('Fijera {version}' / 'PyFiji {version}') and --batch --eval ('3')",
        )
    elif wheel_path is not None:
        # Passing a version keeps verify_wheel from importing the checkout.
        version = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))["project"]["version"]

    if wheel_path is not None:
        wheel_errs = list(
            build_onefolder.verify_wheel(wheel_path, expected_version=version or None)
        )
        _record("wheel", wheel_errs, f"{wheel_path} verified")

    if sdist_path is not None:
        _record("sdist", build_onefolder.verify_sdist(sdist_path), f"{sdist_path} verified")

    if accel_wheel_path is not None:
        _record(
            "accelerator wheel", verify_accel_wheel(accel_wheel_path), f"{accel_wheel_path} verified"
        )

    if accel_sdist_path is not None:
        _record(
            "accelerator sdist", verify_accel_sdist(accel_sdist_path), f"{accel_sdist_path} verified"
        )

    if dist_path is not None:
        dist_errs = list(build_onefolder.verify_bundle(dist_path))
        dist_errs += build_onefolder.find_missing_dependency_licenses(
            pathlib.Path(dist_path) / "fijera"
        )
        _record("one-folder dist", dist_errs, f"{dist_path} verified")

    return summary, all_errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Fijera pre-release verification gate."
    )
    parser.add_argument(
        "--artifacts-only",
        action="store_true",
        help="verify only the supplied artifacts, skipping checkout imports and CLI smoke tests",
    )
    parser.add_argument(
        "--wheel",
        type=pathlib.Path,
        default=None,
        help="optional path to a built .whl file to verify",
    )
    parser.add_argument(
        "--sdist",
        type=pathlib.Path,
        help="optional path to a built .tar.gz source distribution to verify",
    )
    parser.add_argument(
        "--accel-wheel",
        type=pathlib.Path,
        help="optional path to a built fijera-accel wheel to verify",
    )
    parser.add_argument(
        "--accel-sdist",
        type=pathlib.Path,
        help="optional path to a built fijera-accel source distribution to verify",
    )
    parser.add_argument(
        "--dist",
        type=pathlib.Path,
        default=None,
        help="optional path to a PyInstaller dist root (containing fijera/) to verify",
    )
    args = parser.parse_args(argv)
    if args.artifacts_only and not any(
        (args.wheel, args.sdist, args.accel_wheel, args.accel_sdist, args.dist)
    ):
        parser.error("--artifacts-only requires at least one artifact path")

    summary, all_errors = run_release_checks(
        wheel_path=args.wheel,
        sdist_path=args.sdist,
        accel_wheel_path=args.accel_wheel,
        accel_sdist_path=args.accel_sdist,
        dist_path=args.dist,
        artifacts_only=args.artifacts_only,
    )

    passed = sum(1 for _, ok, _ in summary if ok)
    total = len(summary)
    for label, ok, detail in summary:
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {label}: {detail}")

    if all_errors:
        print(
            f"\nRelease check FAILED ({passed}/{total} checks passed):",
            file=sys.stderr,
        )
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"\nRelease check PASSED ({passed}/{total} checks).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
