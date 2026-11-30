"""Nautilus-Erweiterung: „An iPhone senden“ direkt im Rechtsklick-Menü.

Benötigt das Paket nautilus-python.
"""
import os
import subprocess

from gi.repository import GObject, Nautilus


def _basis():
    pfad = os.path.expanduser("~/.config/iphone-drop/config")
    try:
        with open(pfad) as f:
            for zeile in f:
                if zeile.strip().startswith("BASIS="):
                    wert = zeile.split("=", 1)[1].strip().strip('"').strip("'")
                    return os.path.expandvars(wert)
    except OSError:
        pass
    return os.path.expanduser("~/Send")


class SendToIPhone(GObject.GObject, Nautilus.MenuProvider):
    def _send(self, menu, files):
        pfade = [f.get_location().get_path() for f in files]
        subprocess.Popen(["cp", "--", *pfade, os.path.join(_basis(), "iPhone")])

    def get_file_items(self, files):
        if not files or any(f.get_uri_scheme() != "file" or f.is_directory() for f in files):
            return []
        item = Nautilus.MenuItem(name="SendToIPhone::send", label="An iPhone senden")
        item.connect("activate", self._send, files)
        return [item]
