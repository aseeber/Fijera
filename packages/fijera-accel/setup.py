"""Build script for the `fijera-accel` pure-C11 extension module."""
from __future__ import annotations

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext


class _C11BuildExt(build_ext):
    """Apply strict IEEE-754 (no FMA contraction, no fast-math) C11 flags per compiler."""

    def build_extensions(self) -> None:
        ctype = self.compiler.compiler_type
        if ctype == "msvc":
            extra_args = ["/O2", "/std:c11", "/fp:precise", "/W3"]
        else:
            extra_args = [
                "-O3",
                "-std=c11",
                "-ffp-contract=off",
                "-fno-fast-math",
                "-Wall",
                "-Wextra",
            ]
        for ext in self.extensions:
            ext.extra_compile_args = list(extra_args)
        super().build_extensions()


_SOURCES = [
    "src/fijera_accel/_kernels.c",
    "src/fijera_accel/jpeg_kernel.c",
    "src/fijera_accel/edm_kernel.c",
    "src/fijera_accel/maxfinder_kernel.c",
    "src/fijera_accel/floodfill_kernel.c",
    "src/fijera_accel/binary_kernel.c",
    "src/fijera_accel/composite_kernel.c",
    "src/fijera_accel/filters_kernel.c",
    "src/fijera_accel/transforms_kernel.c",
]

setup(
    ext_modules=[
        Extension(
            name="fijera_accel._kernels",
            sources=_SOURCES,
            depends=["src/fijera_accel/_kernels.h"],
            include_dirs=["src/fijera_accel"],
        )
    ],
    cmdclass={"build_ext": _C11BuildExt},
)
