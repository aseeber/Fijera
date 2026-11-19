"""TRANSCRIPTION — ij/plugin/ProxySettings.java, `Edit > Options > Proxy Settings...`.

81 lines, one menu row (`Proxy Settings...`, `IJ_Props.txt:111`). Prompts for
`Proxy server:`, `Port:`, and `Or, use system proxy settings`, then updates
`"proxy.server"` / `"proxy.port"` in `prefs`, `USE_SYSTEM_PROXIES` in
`prefs.OPTIONS2`, and the module's proxy properties mirror.
"""
from __future__ import annotations

import math

#: `Prefs.USE_SYSTEM_PROXIES` (`Prefs.java:56`), bit 0 of `prefs.options2`.
USE_SYSTEM_PROXIES_MASK = 1 << 0

#: Mirror of JVM `System.getProperties()` entries written by `ProxySettings` (`:14, 29-52`).
proxy_properties: dict[str, str] = {}


def _parse_double(s):
    """`Tools.parseDouble`, returning `NaN` on unparseable strings."""
    try:
        return float(s.strip())
    except (ValueError, AttributeError):
        return float("nan")


def _java_int(value):
    """Java `(int)(double)` narrowing cast, turning NaN into 0."""
    if math.isnan(value):
        return 0
    if value >= 2147483647.0:
        return 2147483647
    if value <= -2147483648.0:
        return -2147483648
    return int(value)


def _get_use_system_proxies():
    from pyfiji.ij1 import prefs

    return bool(prefs.get(prefs.OPTIONS2) & USE_SYSTEM_PROXIES_MASK)


def _set_use_system_proxies(value):
    from pyfiji.ij1 import prefs

    word = prefs.get(prefs.OPTIONS2)
    if value:
        word |= USE_SYSTEM_PROXIES_MASK
    else:
        word &= ~USE_SYSTEM_PROXIES_MASK
    prefs.set(prefs.OPTIONS2, word)


class ProxySettings:
    """`ij.plugin.ProxySettings`, `ProxySettings.java:13-81`."""

    def __init__(self):
        from pyfiji.ij1 import prefs

        host = prefs.file_value(".proxy.server")                                   # :15
        self.proxyhost = "" if host is None else host                              # :15
        port_raw = prefs.file_value(".proxy.port")                                 # :16
        port_val = _parse_double(port_raw) if port_raw is not None else 8080.0
        self.proxyport = 8080 if math.isnan(port_val) else int(port_val)           # :16

    def run(self, arg):
        """`ProxySettings.run(String)`, `ProxySettings.java:18-55`."""
        from pyfiji.ij1 import options, prefs

        # :19 — `if (IJ.getApplet()!=null) return;` (desktop PyFiji has no applet).
        host = proxy_properties.get("http.proxyHost")                              # :20
        if host is not None:                                                       # :21
            self.proxyhost = host
        port = proxy_properties.get("http.proxyPort")                              # :22
        if port is not None:                                                       # :23
            port_number = _parse_double(port)                                      # :24
            if not math.isnan(port_number):                                        # :25
                self.proxyport = int(port_number)                                  # :26
        if not self.show_dialog():                                                 # :28
            return
        if self.proxyhost != "":                                                   # :29
            proxy_properties["proxySet"] = "true"                                  # :30
        else:
            proxy_properties["proxySet"] = "false"                                 # :32
        proxy_properties["http.proxyHost"] = self.proxyhost                        # :33
        proxy_properties["http.proxyPort"] = str(self.proxyport)                   # :34
        prefs.set_string("proxy.server", self.proxyhost)                           # :35
        prefs.set_string("proxy.port", int_str := str(int(self.proxyport)))        # :36
        del int_str
        https_host = proxy_properties.get("https.proxyHost")                       # :37
        if https_host is None:                                                     # :38
            https_host = self.proxyhost                                            # :39
        https_port = self.proxyport                                                # :41
        https_system_port = proxy_properties.get("https.proxyPort")                # :42
        if https_system_port is not None:                                          # :43
            port_number = _parse_double(https_system_port)                         # :44
            if not math.isnan(port_number):                                        # :45
                https_port = int(port_number)                                      # :46
        proxy_properties["https.proxyHost"] = https_host                           # :48
        proxy_properties["https.proxyPort"] = str(https_port)                      # :49
        use_sys = _get_use_system_proxies()                                        # :51
        proxy_properties["java.net.useSystemProxies"] = "true" if use_sys else "false"
        if options.debug_mode:                                                     # :53
            self.log_properties()                                                  # :54

    def log_properties(self):
        """`ProxySettings.logProperties()`, `ProxySettings.java:57-64`."""
        from pyfiji.ij1.ij import IJ

        IJ.log("proxy set: " + str(proxy_properties.get("proxySet")))              # :58
        IJ.log("http proxy host: " + str(proxy_properties.get("http.proxyHost")))  # :59
        IJ.log("http proxy port: " + str(proxy_properties.get("http.proxyPort")))  # :60
        IJ.log("https proxy host: " + str(proxy_properties.get("https.proxyHost")))  # :61
        IJ.log("https proxy port: " + str(proxy_properties.get("https.proxyPort")))  # :62
        IJ.log("java.net.useSystemProxies: "                                       # :63
               + str(proxy_properties.get("java.net.useSystemProxies")))

    def show_dialog(self):
        """`ProxySettings.showDialog()`, `ProxySettings.java:66-79`."""
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.ij import URL2

        gd = GenericDialog("Proxy Settings")                                       # :67
        gd.add_string_field("Proxy server:", self.proxyhost, 15)                   # :68
        gd.add_numeric_field("Port:", self.proxyport, 0)                           # :69
        gd.add_checkbox("Or, use system proxy settings",                           # :70
                        _get_use_system_proxies())
        gd.add_help(URL2 + "/docs/menus/edit.html#proxy")                          # :71
        gd.show_dialog()                                                           # :72
        if gd.was_canceled:                                                        # :73
            return False                                                           # :74
        self.proxyhost = gd.get_next_string()                                      # :75
        self.proxyport = _java_int(gd.get_next_number())                           # :76
        _set_use_system_proxies(gd.get_next_boolean())                             # :77
        return True                                                                # :78


MENU_ROWS = {"Proxy Settings...": ""}
MENU_COMMAND = ProxySettings
