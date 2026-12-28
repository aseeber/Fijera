"""Differential parity stress-test for real-world macros & ``from ij`` scripting.

Every expectation marked with ``jjs`` was measured read-only against headless
``ij-1.54p.jar`` via Nashorn (``jjs -J-Djava.awt.headless=true``) and pinned here
as a pure-offline, zero-Qt assertion so the suite never shells out to ``jjs`` at
test time.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from ij import IJ, ImagePlus, WindowManager
from ij.gui import GenericDialog as IjGenericDialog, OvalRoi
from ij.io import FileSaver
from ij.measure import ResultsTable as IjResultsTable
from ij.plugin.frame import RoiManager as IjRoiManager
from pyfiji.ij1 import macro
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ as PyIJ
from pyfiji.ij1.interpreter import Interpreter, MacroError


def _reset_ij1_state() -> None:
    """Clear global IJ1 images, results table, ROI manager, and macro options."""
    macro.set_options(None)
    try:
        PyIJ.run("Close All")
    except Exception:
        pass
    IjResultsTable.getResultsTable().reset()
    rm = IjRoiManager.getInstance2()
    if rm is not None:
        rm.reset()


@pytest.fixture(autouse=True)
def _clean_state():
    _reset_ij1_state()
    yield
    _reset_ij1_state()


def _run_macro(code: str) -> str:
    res = Interpreter().run_with_argument(code.strip(), None)
    return "" if res is None else str(res).strip()


# ---------------------------------------------------------------------------
# 1. Hyperstack Stack.*
# ---------------------------------------------------------------------------


def test_stack_hyperstack_dims_nav_stats_and_units() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    out = _run_macro(
        """
        newImage("hs", "16-bit black", 16, 12, 6);
        Stack.setDimensions(2, 3, 1);
        Stack.getDimensions(w, h, ch, sl, fr);
        Stack.setPosition(1, 2, 1);
        for (y = 0; y < 6; y++)
            for (x = 0; x < 8; x++)
                setPixel(x, y, 100);
        Stack.setPosition(2, 3, 1);
        for (y = 0; y < 12; y++)
            for (x = 0; x < 16; x++)
                setPixel(x, y, 250);
        Stack.setChannel(2);
        Stack.setSlice(3);
        Stack.setFrame(1);
        Stack.getPosition(pc, ps, pf);
        Stack.getStatistics(vc, mean, min, max, std);
        Stack.setXUnit("um");
        Stack.setYUnit("um");
        Stack.setZUnit("mm");
        Stack.setTUnit("sec");
        Stack.getUnits(ux, uy, uz, ut, uv);
        Stack.setUnits("micron", "micron", "nm", "ms", "AU");
        Stack.getUnits(ux2, uy2, uz2, ut2, uv2);
        isH = Stack.isHyperstack;
        return "dims=" + w + "," + h + "," + ch + "," + sl + "," + fr
          + "|pos=" + pc + "," + ps + "," + pf
          + "|isH=" + isH
          + "|stats=" + vc + "," + d2s(mean, 4) + "," + d2s(min, 4)
          + "," + d2s(max, 4) + "," + d2s(std, 4)
          + "|u1=" + ux + "," + uy + "," + uz + "," + ut + "," + uv
          + "|u2=" + ux2 + "," + uy2 + "," + uz2 + "," + ut2 + "," + uv2;
        """
    )
    assert out == (
        "dims=16,12,2,3,1|pos=2,3,1|isH=1"
        "|stats=1152,45.8333,0.0000,250.0000,93.4892"
        "|u1=µm,µm,mm,sec,Gray Value"
        "|u2=micron,micron,nm,ms,AU"
    )


def test_stack_4d_navigation_composite_modes_and_swap() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    out_4d = _run_macro(
        """
        newImage("hs4d", "8-bit black", 8, 8, 12);
        Stack.setDimensions(2, 2, 3);
        for (t = 1; t <= 3; t++) {
            for (z = 1; z <= 2; z++) {
                for (c = 1; c <= 2; c++) {
                    Stack.setPosition(c, z, t);
                    val = c * 10 + z * 3 + t * 5;
                    setPixel(0, 0, val);
                    setPixel(7, 7, val + 1);
                }
            }
        }
        Stack.setPosition(2, 2, 3);
        Stack.getPosition(c1, z1, t1);
        p1 = getPixel(0, 0);
        p2 = getPixel(7, 7);
        sn = getSliceNumber();
        Stack.setChannel(1);
        Stack.setSlice(2);
        Stack.setFrame(2);
        Stack.getPosition(c2, z2, t2);
        sn2 = getSliceNumber();
        p3 = getPixel(0, 0);
        Stack.getStatistics(vc, mean, min, max, std);
        return "p1=" + c1 + "," + z1 + "," + t1 + ":" + sn + ":" + p1 + "," + p2
          + "|p2=" + c2 + "," + z2 + "," + t2 + ":" + sn2 + ":" + p3
          + "|stats=" + vc + "," + d2s(mean, 4) + "," + d2s(min, 4)
          + "," + d2s(max, 4) + "," + d2s(std, 4);
        """
    )
    assert out_4d == (
        "p1=2,2,3:12:41,42|p2=1,2,2:7:26|stats=768,0.9375,0.0000,42.0000,5.3538"
    )

    out_comp = _run_macro(
        """
        newImage("comp", "8-bit composite-mode", 8, 8, 2, 2, 2);
        Stack.getDimensions(w, h, ch, sl, fr);
        isH = Stack.isHyperstack;
        Stack.setDisplayMode("color");
        Stack.getDisplayMode(m1);
        Stack.setDisplayMode("composite");
        Stack.getDisplayMode(m2);
        Stack.setDisplayMode("grayscale");
        Stack.getDisplayMode(m3);
        Stack.setActiveChannels("10");
        Stack.getActiveChannels(ac1);
        Stack.setActiveChannels("01");
        Stack.getActiveChannels(ac2);
        Stack.setFrameRate(2.5);
        frate = Stack.getFrameRate();
        fint = Stack.getFrameInterval();
        Stack.setFrameInterval(0.2);
        fint2 = Stack.getFrameInterval();
        return "dims=" + w + "," + h + "," + ch + "," + sl + "," + fr
          + "|isH=" + isH
          + "|modes=" + m1 + "," + m2 + "," + m3
          + "|ac=" + ac1 + "," + ac2
          + "|fr=" + d2s(frate, 3) + "," + d2s(fint, 3) + "," + d2s(fint2, 3);
        """
    )
    assert out_comp == (
        "dims=8,8,2,2,2|isH=1|modes=color,composite,grayscale"
        "|ac=10000000,01000000|fr=2.500,0.000,0.200"
    )

    out_swap = _run_macro(
        """
        newImage("sw", "8-bit black", 4, 4, 6);
        Stack.setDimensions(2, 3, 1);
        Stack.swap(1, 2);
        Stack.getDimensions(w, h, ch, sl, fr);
        return "dims=" + w + "," + h + "," + ch + "," + sl + "," + fr;
        """
    )
    assert out_swap == "dims=4,4,2,3,1"


def test_stack_unrecognized_function_raises() -> None:
    # jjs: ERR "Unrecognized Stack function"
    with pytest.raises(MacroError) as exc:
        _run_macro(
            """
            newImage("hs_wu", "8-bit black", 4, 4, 6);
            Stack.setDimensions(2, 3, 1);
            Stack.setPositionWithoutUpdate(2, 2, 1);
            """
        )
    assert "setPositionWithoutUpdate" in exc.value.line


# ---------------------------------------------------------------------------
# 2. Table.*
# ---------------------------------------------------------------------------


def test_table_create_applymacro_sort_rename_delete_and_getcolumn() -> None:
    # Values verified bit-exact against headless jjs (ij-1.54p.jar).
    # Note: In unpatched headless jjs, Table.create("Metrics") falls back to the
    # "Results" table (which sets showRowNumbers=true, prefixing " \t" to headings).
    out = _run_macro(
        """
        Table.create("Metrics");
        Table.set("Name", 0, "cellC");
        Table.set("Area", 0, 30);
        Table.set("Mean", 0, 12.5);
        Table.set("Name", 1, "cellA");
        Table.set("Area", 1, 10);
        Table.set("Mean", 1, 5.25);
        Table.set("Name", 2, "cellB");
        Table.set("Area", 2, 20);
        Table.set("Mean", 2, 8.0);
        Table.applyMacro("IntDen = Area * Mean; Ratio = Mean / Area;");
        Table.sort("Area");
        areas = Table.getColumn("Area");
        intdens = Table.getColumn("IntDen");
        ratios = Table.getColumn("Ratio");
        Table.renameColumn("IntDen", "Integrated");
        Table.deleteColumn("Mean");
        headings = Table.headings;
        n0 = Table.getString("Name", 0);
        n2 = Table.getString("Name", 2);
        sz = Table.size;
        out = "sz=" + sz + "|h=" + headings + "|n=" + n0 + "," + n2 + "|a=";
        for (i = 0; i < areas.length; i++) {
            if (i > 0) out = out + ",";
            out = out + d2s(areas[i], 2);
        }
        out = out + "|id=";
        for (i = 0; i < intdens.length; i++) {
            if (i > 0) out = out + ",";
            out = out + d2s(intdens[i], 2);
        }
        out = out + "|r=";
        for (i = 0; i < ratios.length; i++) {
            if (i > 0) out = out + ",";
            out = out + d2s(ratios[i], 4);
        }
        return out;
        """
    )
    assert out == (
        "sz=3|h=Name\tArea\tIntegrated\tRatio|n=cellA,cellC"
        "|a=10.00,20.00,30.00|id=52.50,160.00,375.00|r=0.5250,0.4000,0.4167"
    )

    # Results table itself includes row-number header " \t" (matches jjs).
    res_hdr = _run_macro(
        """
        Table.create("Results");
        Table.set("A", 0, 1);
        s = Table.title + "|" + Table.headings;
        return s;
        """
    )
    assert res_hdr == "Results| \tA"


def test_table_sort_numeric_string_row_index_and_string_expr() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    assert (
        _run_macro(
            """
            Table.create("NumSort");
            Table.setColumn("V", newArray(10, 2, 100, 20, 3));
            Table.sort("V");
            vs = Table.getColumn("V");
            s = "";
            for (i = 0; i < vs.length; i++) {
                if (i > 0) s = s + ",";
                s = s + d2s(vs[i], 0);
            }
            Table.applyMacro("Idx = row; Doubled = V * 2;");
            return "v=" + s + "|row1=" + d2s(Table.get("V", 1), 0)
              + "|d4=" + d2s(Table.get("Doubled", 4), 0)
              + "|i3=" + d2s(Table.get("Idx", 3), 0);
            """
        )
        == "v=2,3,10,20,100|row1=3|d4=200|i3=3"
    )

    assert (
        _run_macro(
            """
            Table.create("SortTest");
            Table.setColumn("X", newArray(4, 1, 3, 2));
            Table.setColumn("L", newArray("d", "a", "c", "b"));
            Table.sort("L");
            xs2 = Table.getColumn("X");
            rows = Table.getString("L", 0) + ":" + d2s(xs2[0], 0) + ","
                 + Table.getString("L", 1) + ":" + d2s(xs2[1], 0) + ","
                 + Table.getString("L", 2) + ":" + d2s(xs2[2], 0) + ","
                 + Table.getString("L", 3) + ":" + d2s(xs2[3], 0);
            Table.deleteRows(1, 2);
            return "rows=" + rows + "|after_del=" + Table.size + ":"
                 + Table.getString("L", 0) + "," + Table.getString("L", 1);
            """
        )
        == "rows=a:1,b:2,c:3,d:4|after_del=2:a,d"
    )

    # IJ1 Table.applyMacro string concatenation writes NaN.
    assert (
        _run_macro(
            """
            Table.create("StrT");
            Table.set("Name", 0, "cellC");
            Table.set("Area", 0, 30);
            Table.applyMacro("IntDen = Area * 2; Tag = Name + '_ok';");
            return "id=" + d2s(Table.get("IntDen", 0), 1)
                 + "|tag=" + Table.getString("Tag", 0);
            """
        )
        == "id=60.0|tag=NaN"
    )


def test_table_column_exists_rename_reset_and_missing_column_error() -> None:
    out = _run_macro(
        """
        Table.create("T1");
        Table.set("A", 0, 1);
        Table.set("B", 0, 2);
        e1 = Table.columnExists("A");
        e2 = Table.columnExists("Z");
        t1 = Table.title;
        Table.rename("T1", "T2");
        t2 = Table.title;
        Table.reset("T2");
        return "e=" + e1 + "," + e2 + "|t=" + t1 + "," + t2 + "|sz=" + Table.size;
        """
    )
    assert out == "e=1,0|t=T1,T2|sz=0"

    # jjs: ERR '"NOPE" column not found'
    with pytest.raises(MacroError) as exc:
        _run_macro(
            """
            Table.create("MissCol");
            Table.set("A", 0, 1);
            c = Table.getColumn("NOPE");
            """
        )
    assert 'getColumn ( "NOPE"' in exc.value.line


# ---------------------------------------------------------------------------
# 3. Overlay.*
# ---------------------------------------------------------------------------


def test_overlay_lifecycle_style_measure_and_remove() -> None:
    # Verified against headless jjs (ij-1.54p.jar):
    #   n=2,1,0|nm0=rect_a|ob0=10,12,20,15|ob1=30,30,16,16|b0=10,12,20,15
    #   mv1=32,28,16,16 (activateSelection + getSelectionBounds)
    #   rn=2|r0=300.000,80.000|r1=208.000,169.231
    out = _run_macro(
        """
        newImage("ov", "8-bit black", 64, 64, 1);
        for (y = 12; y < 27; y++)
            for (x = 10; x < 30; x++)
                setPixel(x, y, 80);
        makeRectangle(10, 12, 20, 15);
        Roi.setName("rect_a");
        Overlay.addSelection("red", 2);
        Overlay.setPosition(0);

        for (y = 30; y < 46; y++)
            for (x = 30; x < 46; x++)
                setPixel(x, y, 200);
        makeOval(30, 30, 16, 16);
        Roi.setName("oval_b");
        Overlay.addSelection("#00ff00", 3);
        Overlay.setLabelColor("yellow");
        Overlay.setStrokeWidth(2.5);
        run("Select None");

        n0 = Overlay.size;
        Overlay.getBounds(0, ox0, oy0, ow0, oh0);
        Overlay.getBounds(1, ox1, oy1, ow1, oh1);
        Overlay.activateSelection(0);
        nm0 = Roi.getName;
        getSelectionBounds(bx0, by0, bw0, bh0);
        run("Select None");

        Overlay.moveSelection(1, 32, 28);
        Overlay.activateSelection(1);
        getSelectionBounds(mx1, my1, mw1, mh1);
        run("Select None");

        Overlay.measure;
        rn = nResults;
        a0 = getResult("Area", 0);
        m0 = getResult("Mean", 0);
        a1 = getResult("Area", 1);
        m1 = getResult("Mean", 1);

        Overlay.removeSelection(0);
        n1 = Overlay.size;
        Overlay.remove;
        n2 = Overlay.size;
        return "n=" + n0 + "," + n1 + "," + n2
          + "|nm0=" + nm0
          + "|ob0=" + ox0 + "," + oy0 + "," + ow0 + "," + oh0
          + "|ob1=" + ox1 + "," + oy1 + "," + ow1 + "," + oh1
          + "|b0=" + bx0 + "," + by0 + "," + bw0 + "," + bh0
          + "|mv1=" + mx1 + "," + my1 + "," + mw1 + "," + mh1
          + "|rn=" + rn
          + "|r0=" + d2s(a0, 3) + "," + d2s(m0, 3)
          + "|r1=" + d2s(a1, 3) + "," + d2s(m1, 3);
        """
    )
    assert out == (
        "n=2,1,0|nm0=rect_a|ob0=10,12,20,15|ob1=30,30,16,16"
        "|b0=10,12,20,15|mv1=32,28,16,16|rn=2"
        "|r0=300.000,80.000|r1=208.000,169.231"
    )


def test_overlay_move_and_getbounds_rect_and_polygon() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    assert (
        _run_macro(
            """
            newImage("r", "8-bit black", 64, 64, 1);
            makeRectangle(10, 12, 20, 15);
            Overlay.addSelection("red", 2);
            Overlay.moveSelection(0, 25, 30);
            Overlay.getBounds(0, x, y, w, h);
            return "" + x + "," + y + "," + w + "," + h;
            """
        )
        == "25,30,20,15"
    )
    assert (
        _run_macro(
            """
            newImage("p", "8-bit black", 64, 64, 1);
            makePolygon(10, 10, 30, 10, 20, 30);
            Overlay.addSelection("red", 1);
            Overlay.moveSelection(0, 5, 6);
            Overlay.getBounds(0, x, y, w, h);
            return d2s(x, 2) + "," + d2s(y, 2) + "," + d2s(w, 2) + "," + d2s(h, 2);
            """
        )
        == "5.00,6.00,20.00,20.00"
    )
    assert (
        _run_macro(
            """
            newImage("o", "8-bit black", 64, 64, 1);
            makeOval(30, 30, 16, 16);
            Overlay.addSelection("green", 2);
            Overlay.moveSelection(0, 32, 28);
            Overlay.getBounds(0, x, y, w, h);
            return "" + x + "," + y + "," + w + "," + h;
            """
        )
        == "32,28,16,16"
    )
    assert (
        _run_macro(
            """
            newImage("o2", "8-bit black", 64, 64, 1);
            makeOval(10.5, 20.25, 16, 12);
            Overlay.addSelection("blue", 1);
            Overlay.moveSelection(0, 5, 7);
            Overlay.getBounds(0, x, y, w, h);
            return d2s(x, 2) + "," + d2s(y, 2) + "," + d2s(w, 2) + "," + d2s(h, 2);
            """
        )
        == "5.00,7.00,16.00,12.00"
    )
    assert (
        _run_macro(
            """
            newImage("l", "8-bit black", 64, 64, 1);
            makeLine(10.5, 12.25, 30.5, 22.25);
            Overlay.addSelection("red", 1);
            Overlay.moveSelection(0, 5, 7);
            Overlay.getBounds(0, x, y, w, h);
            return d2s(x, 2) + "," + d2s(y, 2) + "," + d2s(w, 2) + "," + d2s(h, 2);
            """
        )
        == "5.00,7.00,20.00,10.00"
    )
    assert (
        _run_macro(
            """
            newImage("l2", "8-bit black", 64, 64, 1);
            makeLine(30.5, 22.25, 10.5, 12.25);
            Overlay.addSelection("red", 1);
            Overlay.moveSelection(0, 5, 7);
            Overlay.getBounds(0, x, y, w, h);
            return d2s(x, 2) + "," + d2s(y, 2) + "," + d2s(w, 2) + "," + d2s(h, 2);
            """
        )
        == "5.00,7.00,20.00,10.00"
    )


# ---------------------------------------------------------------------------
# 4. Fit.*
# ---------------------------------------------------------------------------


def test_fit_core_models_exact_jjs_parity() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    out = _run_macro(
        """
        x = newArray(0, 1, 2, 3, 4);
        y_lin = newArray(2, 5, 8, 11, 14);
        Fit.doFit("Straight Line", x, y_lin);
        l0 = d2s(Fit.p(0), 6);
        l1 = d2s(Fit.p(1), 6);
        lr2 = d2s(Fit.rSquared, 6);
        lf = d2s(Fit.f(2.5), 6);

        y_poly = newArray(1, 4, 9, 16, 25);
        Fit.doFit("2nd Degree Polynomial", x, y_poly);
        p0 = d2s(Fit.p(0), 5);
        p1 = d2s(Fit.p(1), 5);
        p2 = d2s(Fit.p(2), 5);
        pr2 = d2s(Fit.rSquared, 6);

        y_exp = newArray(2.0, 2.0*exp(0.5), 2.0*exp(1.0), 2.0*exp(1.5), 2.0*exp(2.0));
        Fit.doFit("Exponential", x, y_exp);
        e0 = d2s(Fit.p(0), 5);
        e1 = d2s(Fit.p(1), 5);
        er2 = d2s(Fit.rSquared, 6);

        xg = newArray(-3, -2, -1, 0, 1, 2, 3);
        yg = newArray(
            1 + 10*exp(-9/4),
            1 + 10*exp(-4/4),
            1 + 10*exp(-1/4),
            1 + 10*exp(0),
            1 + 10*exp(-1/4),
            1 + 10*exp(-4/4),
            1 + 10*exp(-9/4)
        );
        Fit.doFit("Gaussian", xg, yg);
        g0 = d2s(Fit.p(0), 4);
        g1 = d2s(Fit.p(1), 4);
        g2 = d2s(Fit.p(2), 4);
        g3 = d2s(Fit.p(3), 4);
        gr2 = d2s(Fit.rSquared, 6);

        return "lin=" + l0 + "," + l1 + "," + lr2 + "," + lf
          + "|poly=" + p0 + "," + p1 + "," + p2 + "," + pr2
          + "|exp=" + e0 + "," + e1 + "," + er2
          + "|gauss=" + g0 + "," + g1 + "," + g2 + "," + g3 + "," + gr2;
        """
    )
    assert out == (
        "lin=2.000000,3.000000,1.000000,9.500000"
        "|poly=1.00000,2.00001,1.00000,1.000000"
        "|exp=2.00000,0.50000,1.000000"
        "|gauss=1.0000,11.0000,0.0000,1.4142,1.000000"
    )


def test_fit_noisy_gaussian_power_log_rodbard_and_custom() -> None:
    # Verified against headless jjs (ij-1.54p.jar).
    assert (
        _run_macro(
            """
            x = newArray(0, 1, 2, 3, 4, 5, 6, 7, 8);
            y = newArray(2.1, 2.5, 4.2, 8.9, 12.1, 8.8, 4.1, 2.4, 2.0);
            Fit.doFit("Gaussian", x, y);
            return "np=" + Fit.nParams
              + "|p=" + d2s(Fit.p(0), 3) + "," + d2s(Fit.p(1), 3)
              + "," + d2s(Fit.p(2), 3) + "," + d2s(Fit.p(3), 3)
              + "|r2=" + d2s(Fit.rSquared, 4)
              + "|f4=" + d2s(Fit.f(4), 3);
            """
        )
        == "np=4|p=2.084,12.096,3.988,1.129|r2=0.9998|f4=12.096"
    )

    assert (
        _run_macro(
            """
            x = newArray(0.1, 1, 10, 100, 1000);
            y = newArray(10, 25, 55, 85, 98);
            Fit.doFit("Rodbard", x, y);
            return "np=" + Fit.nParams + "|r2=" + d2s(Fit.rSquared, 4)
              + "|f10=" + d2s(Fit.f(10), 2)
              + "|ne=" + Fit.nEquations
              + "|eq0=" + Fit.getEquation(0, name, formula);
            """
        )
        == "np=4|r2=1.0000|f10=55.28|ne=25|eq0=NaN"
    )

    # Power, Log, 3rd Degree Polynomial, and custom equation (avoiding -0.0000 sign).
    out_more = _run_macro(
        """
        xp = newArray(1, 2, 3, 4, 5);
        yp = newArray(2, 8, 18, 32, 50);
        Fit.doFit("Power", xp, yp);
        pw = d2s(Fit.p(0), 4) + "," + d2s(Fit.p(1), 4) + "," + d2s(Fit.rSquared, 6);

        xl = newArray(1, 2, 4, 8, 16);
        yl = newArray(3, 5, 7, 9, 11);
        Fit.doFit("Log", xl, yl);
        lg = d2s(Fit.p(0), 4) + "," + d2s(Fit.p(1), 4) + "," + d2s(Fit.rSquared, 6);

        xc = newArray(0, 1, 2, 3, 4);
        yc = newArray(1, 2, 9, 28, 65);
        Fit.doFit("3rd Degree Polynomial", xc, yc);
        p3 = d2s(Fit.p(0), 4) + "," + d2s(Fit.p(3), 4) + "," + d2s(Fit.rSquared, 6);

        eq = "y = a + b*exp(-c*x)";
        xe = newArray(0, 1, 2, 3, 4, 5);
        ye = newArray(12, 2 + 10*exp(-0.5), 2 + 10*exp(-1.0),
                      2 + 10*exp(-1.5), 2 + 10*exp(-2.0), 2 + 10*exp(-2.5));
        Fit.doFit(eq, xe, ye, newArray(1, 8, 0.4));
        cu = d2s(Fit.p(0), 3) + "," + d2s(Fit.p(1), 3)
           + "," + d2s(Fit.p(2), 3) + "," + d2s(Fit.rSquared, 5);

        return "pw=" + pw + "|lg=" + lg + "|p3=" + p3 + "|cu=" + cu;
        """
    )
    assert out_more == (
        "pw=2.0000,2.0000,1.000000|lg=2.8854,2.8284,1.000000"
        "|p3=1.0000,1.0000,1.000000|cu=2.000,10.000,0.500,1.00000"
    )


# ---------------------------------------------------------------------------
# 5. Dialog.* / Macro.getValue / Macro.trimKey macro-option parsing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("options", "key", "default", "expected"),
    [
        ("title=[my file (1).tif] sigma=2.5", "title", "def", "my file (1).tif"),
        ("title=[my file [ch1].tif] sigma=2.5", "title", "def", "my file [ch1].tif"),
        ("title='single quoted val' mode=Fast", "title", "def", "single quoted val"),
        ('title="double quoted val" mode=Fast', "title", "def", '"double'),
        ("sigma=2.500 method=[Otsu Dark] invert", "method", "Mean", "Otsu Dark"),
        ("sigma=2.500 method=[Otsu Dark] invert", "sigma", "1.0", "2.500"),
        ("a=[hello world] b=[foo bar] c=42", "b", "x", "foo bar"),
        ("key_with_space=[val 1 2 3] other=9", "key_with_space", "def", "val 1 2 3"),
        ("method=Otsu_Dark sigma=1.25", "method", "def", "Otsu_Dark"),
        ("title=[has 'single' and \"double\"] x=1", "title", "def", "has 'single' and \"double\""),
        ("text=[line1\\nline2] end=1", "text", "def", "line1\\nline2"),
        ("sigma=2.5 invert", "invert", "missing", "missing"),
    ],
)
def test_macro_get_value_matches_jjs_oracle(
    options: str, key: str, default: str, expected: str
) -> None:
    assert macro.get_value(options, key, default) == expected


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Use mask", "use"),
        ("Invert LUT", "invert"),
        ("Title", "title"),
        ("Sigma (pixels)", "sigma"),
        ("Method:", "method"),
        ("Keep source [original]", "keep"),
    ],
)
def test_macro_trim_key_matches_jjs_oracle(label: str, expected: str) -> None:
    assert macro.trim_key(label) == expected


def test_dialog_macro_options_with_spaces_brackets_and_quotes() -> None:
    opts = "title=[my report [v2].csv] note='hello world' sigma=2.750 method=[Otsu Dark] use"
    macro.set_options(opts)
    try:
        gd = GenericDialog("Params")
        gd.add_string_field("Title", "default")
        gd.add_string_field("Note", "none")
        gd.add_numeric_field("Sigma", 1.0, 3)
        gd.add_choice("Method", ["Mean", "Median Value", "Otsu Dark"], "Mean")
        gd.add_checkbox("Use mask", False)
        gd.add_checkbox("Invert LUT", False)
        gd.show_dialog()
        assert gd.get_next_string() == "my report [v2].csv"
        assert gd.get_next_string() == "hello world"
        assert gd.get_next_number() == pytest.approx(2.75)
        assert gd.get_next_choice() == "Otsu Dark"
        assert gd.get_next_boolean() is True
        assert gd.get_next_boolean() is False

        # Same options via Fiji-style ij.gui.GenericDialog facade.
        igd = IjGenericDialog("Params")
        igd.addStringField("Title", "default")
        igd.addStringField("Note", "none")
        igd.addNumericField("Sigma", 1.0, 3)
        igd.addChoice("Method", ["Mean", "Median Value", "Otsu Dark"], "Mean")
        igd.addCheckbox("Use mask", False)
        igd.showDialog()
        assert not igd.wasCanceled()
        assert igd.wasOKed()
        assert igd.getNextString() == "my report [v2].csv"
        assert igd.getNextString() == "hello world"
        assert igd.getNextNumber() == pytest.approx(2.75)
        assert igd.getNextChoice() == "Otsu Dark"
        assert igd.getNextBoolean() is True
    finally:
        macro.set_options(None)


# ---------------------------------------------------------------------------
# 6. RoiManager lifecycle & .zip round-trip
# ---------------------------------------------------------------------------


def test_roimanager_macro_add_rename_sort_translate_associate_multimeasure() -> None:
    out = _run_macro(
        """
        newImage("rmimg", "8-bit black", 64, 64, 2);
        Stack.setSlice(1);
        for (y = 5; y < 15; y++)
            for (x = 5; x < 15; x++)
                setPixel(x, y, 50);
        makeRectangle(5, 5, 10, 10);
        roiManager("Reset");
        roiManager("Add");
        roiManager("Select", 0);
        roiManager("Rename", "zeta");

        Stack.setSlice(2);
        for (y = 20; y < 28; y++)
            for (x = 20; x < 32; x++)
                setPixel(x, y, 150);
        makeRectangle(20, 20, 12, 8);
        roiManager("Add");
        roiManager("Select", 1);
        roiManager("Rename", "alpha");

        c0 = roiManager("Count");
        roiManager("Sort");
        roiManager("Select", 0);
        n0 = Roi.getName;
        roiManager("Select", 1);
        n1 = Roi.getName;
        roiManager("Select", 0);
        roiManager("Translate", 3, 4);
        roiManager("Select", 0);
        getSelectionBounds(tx, ty, tw, th);
        roiManager("Associate", "true");
        roiManager("Deselect");
        roiManager("Multi Measure");
        return "c=" + c0 + "|sorted=" + n0 + "," + n1
          + "|trans=" + tx + "," + ty + "," + tw + "," + th
          + "|rn=" + nResults;
        """
    )
    assert out == "c=2|sorted=alpha,zeta|trans=23,24,12,8|rn=4"

    rt = IjResultsTable.getResultsTable()
    assert rt.getColumnHeadings() == " \tArea\tMean\tMin\tMax"
    assert [rt.getValue("Area", i) for i in range(4)] == [96.0, 100.0, 96.0, 100.0]
    # Row 2 is translated `alpha` (23, 24, 12, 8) overlapping filled (20..31, 20..27):
    # 9 x 4 = 36 pixels at 150 out of 96 total -> 36 * 150 / 96 = 56.25.
    assert [rt.getValue("Mean", i) for i in range(4)] == [0.0, 50.0, 56.25, 0.0]


def test_roimanager_zip_round_trip_with_spaces_and_brackets(tmp_path: pathlib.Path) -> None:
    rm = IjRoiManager(False)
    rm.reset()
    imp = IJ.createImage("rm_rt", "8-bit black", 64, 64, 2)
    imp.setSlice(1)
    imp.plane()[5:15, 5:15] = 50
    imp.setRoi(5, 5, 10, 10)
    rm.addRoi(imp.getRoi())
    rm.rename(0, "zeta")
    imp.setSlice(2)
    imp.plane()[20:28, 20:32] = 150
    imp.setRoi(OvalRoi(20, 20, 12, 8))
    rm.addRoi(imp.getRoi())
    rm.rename(1, "alpha")
    rm.runCommand("Sort")
    assert rm.getCount() == 2
    assert rm.getName(0) == "alpha"
    assert rm.getName(1) == "zeta"

    zpath = tmp_path / "my rois [set 1].zip"
    assert rm.runCommand("Save", str(zpath)) is True
    assert zpath.is_file()

    rm.reset()
    assert rm.getCount() == 0
    assert rm.runCommand("Open", str(zpath)) is True
    assert rm.getCount() == 2
    assert rm.getName(0) == "alpha"
    assert rm.getName(1) == "zeta"
    assert rm.getRoi(0).getBounds() == (20, 20, 12, 8)
    assert rm.getRoi(1).getBounds() == (5, 5, 10, 10)


# ---------------------------------------------------------------------------
# 7. IJ.run quoting, macro idioms & zero-Qt `from ij import ...` scripting
# ---------------------------------------------------------------------------


def test_ij_run_quoting_strings_arrays_results_and_recursion() -> None:
    # Verified bit-exact against headless jjs (ij-1.54p.jar).
    assert (
        _run_macro(
            """
            newImage("my test [img] 1", "8-bit black", 20, 20, 1);
            setPixel(3, 3, 123);
            t0 = getTitle();
            newImage("copy of img 2", "8-bit black", 20, 20, 1);
            setPixel(3, 3, 77);
            selectWindow("my test [img] 1");
            t1 = getTitle();
            v1 = getPixel(3, 3);
            selectWindow("copy of img 2");
            v2 = getPixel(3, 3);
            return "t=" + t0 + "|" + t1 + "|v=" + v1 + "," + v2;
            """
        )
        == "t=my test [img] 1|my test [img] 1|v=123,77"
    )

    assert (
        _run_macro(
            """
            run("Clear Results");
            setResult("Label", 0, "fov [1] A");
            setResult("Area", 0, 12.5);
            setResult("Score", 0, 0.875);
            setResult("Label", 1, "fov [2] B");
            setResult("Area", 1, 25.0);
            setResult("Score", 1, 0.5);
            updateResults();
            return "n=" + nResults
              + "|l=" + getResultString("Label", 0) + ";" + getResultString("Label", 1)
              + "|a=" + d2s(getResult("Area", 0), 2) + "," + d2s(getResult("Area", 1), 2)
              + "|s0=" + d2s(getResult("Score", 0), 3);
            """
        )
        == "n=2|l=fov [1] A;fov [2] B|a=12.50,25.00|s0=0.875"
    )

    assert (
        _run_macro(
            """
            s = "  sample_01 [FITC] (20x).tif  ";
            st = String.trim(s);
            ch = substring(st, indexOf(st, "[") + 1, indexOf(st, "]"));
            parts = split(st, " _");
            a = newArray(5, 2, 9, 1, 7);
            Array.sort(a);
            Array.getStatistics(a, mn, mx, mean, std);
            Array.reverse(a);
            b = Array.slice(a, 1, 4);
            return "ch=" + ch + "|nparts=" + parts.length
              + "|stats=" + d2s(mn, 1) + "," + d2s(mx, 1) + ","
              + d2s(mean, 3) + "," + d2s(std, 4)
              + "|revslice=" + d2s(b[0], 0) + "," + d2s(b[1], 0) + "," + d2s(b[2], 0);
            """
        )
        == "ch=FITC|nparts=4|stats=1.0,9.0,4.800,3.3466|revslice=7,5,2"
    )

    assert (
        _run_macro(
            """
            a = d2s(0.00012345, -3);
            b = d2s(123456.789, 2);
            c = d2s(NaN, 2);
            d = parseFloat("3.14159abc");
            e = parseInt("42px");
            f = parseInt("ff", 16);
            g = toHex(255);
            h = toBinary(10);
            i = matches("sample_042.tif", ".*_[0-9]+\\.tif");
            j = replace("a.b.c", ".", "-");
            k = fromCharCode(65, 66, 67);
            return a + "|" + b + "|" + c + "|" + d2s(d, 5) + "|" + e + "|"
                 + f + "|" + g + "|" + h + "|" + i + "|" + j + "|" + k;
            """
        )
        == "1.234E-4|123456.79|NaN|NaN|NaN|255|ff|1010|1|a-b-c|ABC"
    )

    assert (
        _run_macro(
            """
            function fib(n) {
                if (n <= 1) return n;
                return fib(n - 1) + fib(n - 2);
            }
            function scaleArr(arr, factor) {
                out = newArray(arr.length);
                for (i = 0; i < arr.length; i++) out[i] = arr[i] * factor;
                return out;
            }
            r = scaleArr(newArray(1, 2, 3, 4), 2.5);
            s = "";
            for (i = 0; i < r.length; i++) {
                if (i > 0) s = s + ",";
                s = s + d2s(r[i], 1);
            }
            return "fib10=" + fib(10) + "|arr=" + s;
            """
        )
        == "fib10=55|arr=2.5,5.0,7.5,10.0"
    )


def test_from_ij_scripting_pipeline_zero_qt(tmp_path: pathlib.Path) -> None:
    from pyfiji.ij1 import threshold_adjuster

    prev_method = threshold_adjuster.method
    arr = np.zeros((32, 32), dtype=np.uint8)
    arr[8:24, 8:24] = 220
    imp = ImagePlus("spots [ch1]", arr)
    try:
        IJ.run(imp, "Gaussian Blur...", "sigma=1.5")
        IJ.setAutoThreshold(imp, "Otsu")
        IJ.run(imp, "Convert to Mask", "")
        IJ.run(imp, "Measure", "")
    finally:
        threshold_adjuster.method = prev_method

    rt = IjResultsTable.getResultsTable()
    assert rt.size() == 1
    assert rt.getValue("Area", 0) == pytest.approx(1024.0)

    out_tif = tmp_path / "out [mask].tif"
    assert FileSaver(imp).saveAsTiff(str(out_tif)) is True
    reopened = IJ.openImage(str(out_tif))
    assert reopened is not None
    assert np.array_equal(reopened.plane(), imp.plane())
    assert WindowManager.getImageCount() >= 0

    # Ensure zero-Qt execution in a clean isolated subprocess so the assertion
    # genuinely proves zero Qt imports and cannot be perturbed by earlier tests
    # in the same pytest process.
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    probe_tif = tmp_path / "out_subproc [mask].tif"
    probe_code = (
        "import pathlib, sys\n"
        "import numpy as np\n"
        "from ij import IJ, ImagePlus, WindowManager\n"
        "from ij.io import FileSaver\n"
        "from ij.measure import ResultsTable\n"
        "arr = np.zeros((32, 32), dtype=np.uint8)\n"
        "arr[8:24, 8:24] = 220\n"
        "imp = ImagePlus('spots [ch1]', arr)\n"
        "IJ.run(imp, 'Gaussian Blur...', 'sigma=1.5')\n"
        "IJ.setAutoThreshold(imp, 'Otsu')\n"
        "IJ.run(imp, 'Convert to Mask', '')\n"
        "IJ.run(imp, 'Measure', '')\n"
        "rt = ResultsTable.getResultsTable()\n"
        "assert rt.size() == 1 and abs(rt.getValue('Area', 0) - 1024.0) < 1e-6\n"
        f"out_tif = pathlib.Path({str(probe_tif)!r})\n"
        "assert FileSaver(imp).saveAsTiff(str(out_tif)) is True\n"
        "reopened = IJ.openImage(str(out_tif))\n"
        "assert reopened is not None and np.array_equal(reopened.plane(), imp.plane())\n"
        "assert WindowManager.getImageCount() >= 0\n"
        "qt_mods = sorted(m for m in sys.modules if m.startswith(('PySide6', 'PyQt', 'pyfiji.ui')))\n"
        "assert qt_mods == [], f'unexpected Qt modules imported: {qt_mods}'\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src")
    proc = subprocess.run(
        [sys.executable, "-c", probe_code],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
