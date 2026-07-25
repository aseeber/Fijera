"""Test configuration.

Deliberately does NOT force QT_QPA_PLATFORM=offscreen, which was the obvious
first instinct. The offscreen QPA plugin ships no font database on Windows: a
request for "MS Sans Serif" 15 pt resolves to family '' at size -1, Qt
substitutes a much wider fallback, and the main window measures 976 px instead of
609. Every font-dependent measurement is therefore meaningless offscreen —
including the one ADR 0002's toolkit choice rests on.

So the Qt tests run on the native platform. Nothing is shown: widgets are
constructed but never `show()`n, so no window appears and the suite stays quiet.
Tests that need real font metrics guard on the font resolving and skip with a
reason if it does not — see tests/test_main_window.py.
"""
