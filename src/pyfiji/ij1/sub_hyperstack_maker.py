"""TRANSCRIPTION — ij.plugin.SubHyperstackMaker (`ij/plugin/SubHyperstackMaker.java`).

Creates a substack (sub-hyperstack) from a hyperstack or composite image
over arbitrary channel, slice, and frame lists or range expressions
(``2-14``, ``1-100-2``, ``7,9,25,27``).

Called by :func:`pyfiji.ij1.substack_maker.SubstackMaker.run` when the front
image is a hyperstack or a composite image (``SubstackMaker.java:37-39``).
"""

import re
from collections.abc import Sequence

from pyfiji.ij1 import composite_image, image_processor, image_stack
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

_JAVA_INT_RE = re.compile(r"^[+-]?\d+$")


def _parse_int(token: str) -> int:
    if not _JAVA_INT_RE.match(token):
        raise ValueError(f"Invalid integer: {token}")
    return int(token)


def check(name: str, index: int, count: int) -> None:
    """`SubHyperstackMaker.check`, `SubHyperstackMaker.java:136-141`."""
    if index < 1 or index > count:                                # :137
        raise ValueError(f"Invalid {name} index: {index}")        # :138


def parse_list(plane_string: str, count: int) -> list[int]:
    """`SubHyperstackMaker.parseList`, `SubHyperstackMaker.java:143-183`."""
    result: list[int] = []                                        # :144
    for token in re.split(r"\s*,\s*", plane_string):              # :145
        dash1 = token.find("-")                                   # :146
        dash2 = token.rfind("-")                                  # :147
        if dash1 < 0:                                             # :148
            try:                                                  # :151
                index = _parse_int(token)                         # :152
            except ValueError as exc:                             # :153
                raise ValueError(f"Invalid number: {token}") from exc  # :154
            if index < 1 or index > count:                        # :156
                raise ValueError(f"Invalid number: {token}")      # :157
            result.append(index)                                  # :158
        else:                                                     # :159
            try:                                                  # :162
                lo = _parse_int(token[:dash1])                    # :163
                if dash1 == dash2:                                # :164
                    hi = _parse_int(token[dash1 + 1:])            # :166
                    step = 1                                      # :167
                else:                                             # :168
                    hi = _parse_int(token[dash1 + 1:dash2])       # :170
                    step = _parse_int(token[dash2 + 1:])          # :171
            except ValueError as exc:                             # :173
                raise ValueError(f"Invalid range: {token}") from exc  # :174
            if lo < 1 or lo > hi or hi > count or step < 1:       # :176
                raise ValueError(f"Invalid range: {token}")       # :177
            for index in range(lo, hi + 1, step):                 # :178
                result.append(index)                              # :179
    return result                                                 # :182


def make_subhyperstack(imp, c_spec, z_spec, t_spec):
    """`SubHyperstackMaker.makeSubhyperstack`, `SubHyperstackMaker.java:56-134`.

    Accepts either range/list strings (`:56-61`) or explicit 1-based integer
    sequences (`:63-134`) for C, Z, and T.
    """
    if isinstance(c_spec, str):                                   # :56
        c_list = parse_list(c_spec, imp.n_channels)               # :57
    else:
        c_list = list(c_spec)
    if isinstance(z_spec, str):                                   # :56
        z_list = parse_list(z_spec, imp.n_slices)                 # :58
    else:
        z_list = list(z_spec)
    if isinstance(t_spec, str):                                   # :56
        t_list = parse_list(t_spec, imp.n_frames)                 # :59
    else:
        t_list = list(t_spec)

    if len(c_list) == 0:                                          # :65
        raise ValueError("Must specify at least one channel")     # :66
    if len(z_list) == 0:                                          # :67
        raise ValueError("Must specify at least one slice")       # :68
    if len(t_list) == 0:                                          # :69
        raise ValueError("Must specify at least one frame")       # :70

    input_stack = image_stack.stack_of(imp)                       # :72
    c_count = imp.n_channels                                      # :74
    z_count = imp.n_slices                                        # :75
    t_count = imp.n_frames                                        # :76

    for c in c_list:                                              # :78
        check("C", c, c_count)                                    # :79
    for z in z_list:                                              # :80
        check("Z", z, z_count)                                    # :81
    for t in t_list:                                              # :82
        check("T", t, t_count)                                    # :83

    title = WindowManager.get_unique_name(imp.title)              # :86
    output = IJ.create_hyper_stack(                               # :87
        title, imp.width, imp.height,
        len(c_list), len(z_list), len(t_list), imp.bit_depth(),
    )
    output_stack = image_stack.stack_of(output)                   # :89

    oc = 0                                                        # :92
    for c in c_list:                                              # :93
        oc += 1                                                   # :94
        oz = 0                                                    # :95
        for z in z_list:                                          # :96
            oz += 1                                               # :97
            ot = 0                                                # :98
            for t in t_list:                                      # :99
                ot += 1                                           # :100
                i = imp.stack_index(c, z, t)                      # :101
                oi = output.stack_index(oc, oz, ot)               # :102
                label = input_stack.get_slice_label(i)            # :103
                ip = input_stack.get_processor(i)                 # :104
                output_stack.set_slice_label(label, oi)           # :105
                ip2 = output_stack.get_processor(oi)              # :106
                image_processor.insert(ip2, ip, 0, 0)             # :107
    image_stack.set_stack(output, output_stack)                   # :112

    if imp.composite:                                             # :115
        composite_output = composite_image.new_composite(         # :117-118
            output, imp.display_mode,
        )
        oc = 0                                                    # :119
        for c in c_list:                                          # :120
            oc += 1                                               # :121
            table = composite_image.get_channel_lut(imp, c)       # :122
            composite_image.set_channel_lut(composite_output, table, oc)  # :123
            composite_output.set_position(oc, 1, 1)               # :124
            imp.set_position(c, 1, 1)                             # :125
            lo, hi = imp.display_range()                          # :126-127
            composite_output.set_display_range(lo, hi)            # :128
        output = composite_output                                 # :130
    output.set_calibration(imp.get_calibration())                 # :132
    return output                                                 # :133


class SubHyperstackMaker:
    """`ij.plugin.SubHyperstackMaker`, `SubHyperstackMaker.java:16-185`."""

    @staticmethod
    def make_subhyperstack(imp, c_spec, z_spec, t_spec):
        return make_subhyperstack(imp, c_spec, z_spec, t_spec)

    @staticmethod
    def parse_list(plane_string: str, count: int) -> list[int]:
        return parse_list(plane_string, count)

    @staticmethod
    def check(name: str, index: int, count: int) -> None:
        check(name, index, count)

    def run(self, arg: str = ""):
        """`SubHyperstackMaker.run`, `SubHyperstackMaker.java:18-54`."""
        imp = WindowManager.current_image                         # :20
        if imp is None:                                           # :21
            IJ.show_message("No image open.")                     # :22
            return None                                           # :23
        if imp.stack_size() == 1:                                 # :25
            IJ.show_message("Image is not a stack.")              # :26
            return None                                           # :27
        c_count = imp.n_channels                                  # :29
        z_count = imp.n_slices                                    # :30
        t_count = imp.n_frames                                    # :31
        has_c = c_count > 1                                       # :32
        has_z = z_count > 1                                       # :33
        has_t = t_count > 1                                       # :34

        gd = GenericDialog("Subhyperstack Maker")                 # :37
        gd.add_message(                                           # :38-39
            "Enter a range (e.g. 2-14), a range with increment\n"
            "(e.g. 1-100-2) or a list (e.g. 7,9,25,27)"
        )
        if has_c:                                                 # :40
            gd.add_string_field("Channels:", f"1-{c_count}", 40)
        if has_z:                                                 # :41
            gd.add_string_field("Slices:", f"1-{z_count}", 40)
        if has_t:                                                 # :42
            gd.add_string_field("Frames:", f"1-{t_count}", 40)
        gd.show_dialog()                                          # :43
        if gd.was_canceled:                                       # :44
            return None
        c_string = gd.get_next_string() if has_c else "1"         # :45
        z_string = gd.get_next_string() if has_z else "1"         # :46
        t_string = gd.get_next_string() if has_t else "1"         # :47

        output = make_subhyperstack(imp, c_string, z_string, t_string)  # :50
        output.show()                                             # :53
        return output
