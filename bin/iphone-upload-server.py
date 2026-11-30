#!/usr/bin/env python3
"""Empfangsdienst für den iPhone-Kurzbefehl.

Lauscht nur auf der Tailscale-IP des Laptops. Der Kurzbefehl schickt die
Datei per HTTP POST; Header X-Token (Zugangsschlüssel) und X-Filename
(Dateiname). Der Transport ist durch den WireGuard-Tunnel von Tailscale
verschlüsselt.
"""
import http.server
import os
import pathlib
import subprocess
import urllib.parse

HOME = pathlib.Path.home()
CONF_DIR = HOME / ".config" / "iphone-drop"


def lade_config(pfad):
    werte = {}
    for zeile in pfad.read_text().splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        k, v = zeile.split("=", 1)
        werte[k.strip()] = os.path.expandvars(v.strip().strip('"').strip("'"))
    return werte


CONF = lade_config(CONF_DIR / "config")
HOST = CONF["LAPTOP_IP"]
PORT = int(CONF.get("PORT", 8765))
TOKEN = (CONF_DIR / "token").read_text().strip()
DIR = pathlib.Path(CONF.get("BASIS", str(HOME / "Send"))) / "Receive"
N = str(HOME / ".local/bin/notify-open.sh")
ICON = subprocess.run([str(HOME / ".local/bin/papirus-icon.sh"), "cloud-download"],
                      capture_output=True, text=True).stdout.strip()


def freier_name(name):
    ziel = DIR / name
    stamm, endung = pathlib.Path(name).stem, pathlib.Path(name).suffix
    i = 1
    while ziel.exists():
        ziel = DIR / f"{stamm} ({i}){endung}"
        i += 1
    return ziel


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        if self.headers.get("X-Token") != TOKEN:
            self.send_response(403)
            self.end_headers()
            return

        name = os.path.basename(urllib.parse.unquote(self.headers.get("X-Filename") or "")) or "Datei"
        if name.startswith("."):
            name = "Datei" + name
        DIR.mkdir(parents=True, exist_ok=True)
        ziel = freier_name(name)

        nid = subprocess.run(["notify-send", "-p", "-i", ICON, "Wird vom iPhone empfangen …", ziel.name],
                             capture_output=True, text=True).stdout.strip()

        rest = int(self.headers.get("Content-Length", 0))
        tmp = DIR / f".{ziel.name}.part"
        with open(tmp, "wb") as f:
            while rest > 0:
                chunk = self.rfile.read(min(1 << 20, rest))
                if not chunk:
                    break
                f.write(chunk)
                rest -= len(chunk)

        if rest:
            tmp.unlink(missing_ok=True)
            subprocess.run(["notify-send", "-r", nid, "-i", ICON, "Empfang abgebrochen", ziel.name])
            self.send_response(400)
            self.end_headers()
            return

        tmp.rename(ziel)
        subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", N,
                          "Vom iPhone empfangen", ziel.name, str(DIR), "cloud-download", nid])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
