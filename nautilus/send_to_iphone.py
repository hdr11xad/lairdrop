"""Nautilus-Erweiterung: „An iPhone senden“ (und je weiteres Gerät aus
WEITERE_ZIELE, z. B. „An iPad senden“) direkt im Rechtsklick-Menü.

Benötigt das Paket nautilus-python.
"""
import os
import re
import subprocess

from gi.repository import GObject, Nautilus


def _config():
    werte = {}
    pfad = os.path.expanduser("~/.config/iphone-drop/config")
    try:
        with open(pfad) as f:
            for zeile in f:
                zeile = zeile.strip()
                if "=" in zeile and not zeile.startswith("#"):
                    schluessel, wert = zeile.split("=", 1)
                    werte[schluessel.strip()] = os.path.expandvars(wert.strip().strip('"').strip("'"))
    except OSError:
        pass
    return werte


def _geraete(conf):
    geraete = ["iPhone"]
    for eintrag in conf.get("WEITERE_ZIELE", "").split():
        name = eintrag.split("=", 1)[0]
        if "=" in eintrag and re.fullmatch(r"[A-Za-z0-9_-]+", name):
            geraete.append(name)
    return geraete


class SendToIPhone(GObject.GObject, Nautilus.MenuProvider):
    def _send(self, menu, files, ordner):
        pfade = [f.get_location().get_path() for f in files]
        os.makedirs(ordner, exist_ok=True)
        subprocess.Popen(["cp", "--", *pfade, ordner])

    def get_file_items(self, files):
        if not files or any(f.get_uri_scheme() != "file" or f.is_directory() for f in files):
            return []
        conf = _config()
        basis = conf.get("BASIS") or os.path.expanduser("~/Send")
        items = []
        for geraet in _geraete(conf):
            item = Nautilus.MenuItem(name=f"SendToIPhone::send::{geraet}", label=f"An {geraet} senden")
            item.connect("activate", self._send, files, os.path.join(basis, geraet))
            items.append(item)
        return items
