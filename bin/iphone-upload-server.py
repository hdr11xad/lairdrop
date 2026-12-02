#!/usr/bin/env python3
"""Empfangsdienst für die iPhone-Kurzbefehle.

Lauscht nur auf der Tailscale-IP des Laptops; jede Anfrage braucht den
Header X-Token. Der Transport ist durch den WireGuard-Tunnel von Tailscale
verschlüsselt.

Ist in der Config HOTSPOT gesetzt (Name der WLAN-Verbindung des
iPhone-Hotspots), ist der Dienst zusätzlich direkt im Hotspot erreichbar –
ohne Umweg über ein Tailscale-Relay. Anfragen über andere Netze werden
weiterhin abgewiesen.

  POST /            Datei empfangen (Header X-Filename) -> BASIS/Receive
  POST /clipboard   Zwischenablage vom iPhone -> Zwischenablage des Laptops
  GET  /clipboard   Zwischenablage des Laptops -> iPhone
  GET  /netz        "hotspot", wenn der Laptop gerade am iPhone-Hotspot hängt,
                    sonst "tailscale" – damit wählt der Kurzbefehl den Weg
  GET  /abholen/medien             Anzahl wartender Fotos/Videos in BASIS/Abholen
  GET  /abholen/medien/naechste    älteste davon herunterladen (danach -> Sent)
  GET  /abholen/dateien            dasselbe für alle anderen Dateien
  GET  /abholen/dateien/naechste
"""
import hashlib
import hmac
import http.server
import ipaddress
import json
import mimetypes
import os
import pathlib
import socket
import subprocess
import sys
import urllib.parse
import zipfile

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
BASIS = pathlib.Path(CONF.get("BASIS", str(HOME / "Send")))
DIR = BASIS / "Receive"
ABHOLEN = BASIS / "Abholen"
SENT = BASIS / "Sent"
HOTSPOT = CONF.get("HOTSPOT", "").strip()
TAILSCALE_V6 = ipaddress.ip_network("fd7a:115c:a1e0::/48")


def _ip(text):
    """Adresse normalisieren: Zonen-ID entfernen, ::ffff:a.b.c.d -> a.b.c.d."""
    adr = ipaddress.ip_address(text.split("%", 1)[0])
    if adr.version == 6 and adr.ipv4_mapped:
        return adr.ipv4_mapped
    return adr


def hotspot_adressen():
    """Eigene Adressen auf dem Gerät, das gerade mit dem Hotspot verbunden ist."""
    try:
        aktiv = subprocess.run(["nmcli", "-t", "-f", "DEVICE,NAME", "connection", "show", "--active"],
                               capture_output=True, text=True, timeout=3).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return set()
    geraete = []
    for zeile in aktiv.splitlines():
        geraet, _, name = zeile.partition(":")
        if name.replace("\\:", ":").replace("\\\\", "\\") == HOTSPOT:
            geraete.append(geraet)
    adressen = set()
    for geraet in geraete:
        try:
            info = json.loads(subprocess.run(["ip", "-j", "addr", "show", "dev", geraet],
                                             capture_output=True, text=True, timeout=3).stdout or "[]")
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            continue
        for eintrag in info:
            for a in eintrag.get("addr_info", []):
                adressen.add(_ip(a["local"]))
    return adressen


def zugang_erlaubt(lokal):
    """Nur Anfragen an die Tailscale-Adressen des Laptops – oder an seine Hotspot-Adressen."""
    adr = _ip(lokal)
    if adr == _ip(HOST) or adr in TAILSCALE_V6:
        return True
    return bool(HOTSPOT) and adr in hotspot_adressen()
# --- ab hier gemeinsamer Code ---
MAX_CLIP = 50 * 1024 * 1024  # 50 MB
N = str(HOME / ".local/bin/notify-open.sh")


def icon(name):
    return subprocess.run([str(HOME / ".local/bin/papirus-icon.sh"), name],
                          capture_output=True, text=True).stdout.strip() or name


ICON_DOWN = icon("cloud-download")
ICON_CLIP = icon("edit-paste")


def melden(titel, text, ersetze=""):
    """Einfache Benachrichtigung; gibt die ID zurück."""
    args = ["notify-send", "-p", "-i", ICON_CLIP, titel, text]
    if ersetze:
        args[1:1] = ["-r", ersetze]
    return subprocess.run(args, capture_output=True, text=True).stdout.strip()


def vorschau(daten, typ):
    if typ.startswith("image/"):
        return "Bild"
    text = daten.decode("utf-8", errors="replace").strip().replace("\n", " ⏎ ")
    return text[:80] + ("…" if len(text) > 80 else "") or "(leer)"


def zwischenablage_lesen():
    befehle = (
        ["wl-paste", "--no-newline", "--type", "text/plain;charset=utf-8"],
        ["wl-paste", "--no-newline"],
        ["xclip", "-o", "-selection", "clipboard"],
    )
    for cmd in befehle:
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=3)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0 and r.stdout:
            return r.stdout
    return b""


def zwischenablage_setzen(daten, typ):
    wl = ["wl-copy"] + (["--type", typ] if typ.startswith("image/") else [])
    xc = ["xclip", "-selection", "clipboard", "-i"] + (["-t", typ] if typ.startswith("image/") else [])
    for cmd in (wl, xc):
        try:
            subprocess.run(cmd, input=daten, timeout=5, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
            continue
    return False


SIGNATUREN = (
    (0, b"%PDF", ".pdf"),
    (0, b"\xff\xd8\xff", ".jpg"),
    (0, b"\x89PNG", ".png"),
    (0, b"GIF8", ".gif"),
    (4, b"ftypheic", ".heic"),
    (4, b"ftypheix", ".heic"),
    (4, b"ftypmif1", ".heic"),
    (4, b"ftypqt", ".mov"),
    (4, b"ftypisom", ".mp4"),
    (4, b"ftypmp4", ".mp4"),
    (4, b"ftypM4A", ".m4a"),
    (0, b"ID3", ".mp3"),
    (0, b"{\\rtf", ".rtf"),
)


def endung_raten(pfad, typ):
    """Dateiendung anhand des Inhalts bestimmen (iOS schickt oft Namen ohne Endung)."""
    if zipfile.is_zipfile(pfad):
        with zipfile.ZipFile(pfad) as z:
            namen = z.namelist()
            if "mimetype" in namen:
                mt = z.read("mimetype").decode(errors="ignore").strip()
                for teil, endung in (("text", ".odt"), ("spreadsheet", ".ods"), ("presentation", ".odp")):
                    if mt.endswith(teil):
                        return endung
        for praefix, endung in (("word/", ".docx"), ("xl/", ".xlsx"), ("ppt/", ".pptx")):
            if any(n.startswith(praefix) for n in namen):
                return endung
        return ".zip"
    with open(pfad, "rb") as f:
        kopf = f.read(16)
    for pos, sig, endung in SIGNATUREN:
        if kopf[pos:pos + len(sig)] == sig:
            return endung
    if typ and typ not in ("application/octet-stream", "text/plain"):
        return mimetypes.guess_extension(typ) or ""
    return ""


MEDIEN = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".gif", ".webp",
          ".mov", ".mp4", ".m4v", ".avi"}


def wartende(art):
    """Dateien in BASIS/Abholen, älteste zuerst; art = "medien" oder "dateien"."""
    if not ABHOLEN.is_dir():
        return []
    dateien = [f for f in ABHOLEN.iterdir() if f.is_file() and not f.name.startswith(".")]
    medien = art == "medien"
    dateien = [f for f in dateien if (f.suffix.lower() in MEDIEN) == medien]
    return sorted(dateien, key=lambda f: f.stat().st_mtime)


def frei_in(ordner, name):
    ziel = ordner / name
    stamm, endung = pathlib.Path(name).stem, pathlib.Path(name).suffix
    i = 1
    while ziel.exists():
        ziel = ordner / f"{stamm} ({i}){endung}"
        i += 1
    return ziel


def abhol_meldung_id(name):
    """ID der „Wartet aufs Abholen“-Meldung, die send-to-iphone.sh gespeichert hat."""
    state = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "send-to-iphone" / "abholen"
    datei = state / hashlib.md5(name.encode()).hexdigest()
    try:
        nid = datei.read_text().strip()
        datei.unlink()
        return nid
    except OSError:
        return ""


def freier_name(name):
    ziel = DIR / name
    stamm, endung = pathlib.Path(name).stem, pathlib.Path(name).suffix
    i = 1
    while ziel.exists():
        ziel = DIR / f"{stamm} ({i}){endung}"
        i += 1
    return ziel


class Handler(http.server.BaseHTTPRequestHandler):
    def _antwort(self, code, body=b"", typ="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _token_ok(self):
        lokal = self.connection.getsockname()[0]
        if not zugang_erlaubt(lokal):
            print(f"abgewiesen: Anfrage an {lokal} von {self.client_address[0]} "
                  f"(weder Tailscale noch Hotspot „{HOTSPOT}“)", file=sys.stderr, flush=True)
            self.close_connection = True
            self._antwort(403, "Abgewiesen: falsches Netz\n".encode())
            return False
        # Leerzeichen/Zeilenumbrüche drumherum ignorieren (z. B. vom Kopieren per QR-Code)
        gesendet = (self.headers.get("X-Token") or "").strip()
        if not hmac.compare_digest(gesendet.encode(), TOKEN.encode()):
            grund = "fehlt" if not gesendet else f"falsch ({len(gesendet)} statt {len(TOKEN)} Zeichen)"
            print(f"abgewiesen: Token {grund} – {self.command} {self.path} von {self.client_address[0]}",
                  file=sys.stderr, flush=True)
            self.close_connection = True
            self._antwort(403, f"Token {grund}\n".encode())
            return False
        return True

    def _pfad(self):
        return urllib.parse.urlparse(self.path).path.rstrip("/") or "/"

    # --- Zwischenablage -----------------------------------------------------
    def do_GET(self):
        if not self._token_ok():
            return
        if self._pfad() == "/netz":
            return self._antwort(200, b"hotspot" if HOTSPOT and hotspot_adressen() else b"tailscale")
        teile = self._pfad().strip("/").split("/")
        if teile[0] == "abholen" and len(teile) in (2, 3) and teile[1] in ("medien", "dateien"):
            if len(teile) == 2:
                return self._antwort(200, str(len(wartende(teile[1]))).encode())
            if teile[2] == "naechste":
                return self._abholen(teile[1])
        if self._pfad() != "/clipboard":
            return self._antwort(404)
        daten = zwischenablage_lesen()
        if daten:
            melden("Zwischenablage ans iPhone", vorschau(daten, "text/plain"))
        else:
            melden("Zwischenablage ist leer", "Nichts ans iPhone übertragen")
        self._antwort(200, daten)

    # --- Abholen (Laptop -> iPhone, direkt) ---------------------------------
    def _abholen(self, art):
        liste = wartende(art)
        if not liste:
            return self._antwort(404)
        f = liste[0]
        typ = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        ascii_name = f.name.encode("ascii", "replace").decode().replace('"', "_").replace("?", "_")
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(f.stat().st_size))
        self.send_header("Content-Disposition", f'attachment; filename="{ascii_name}"; '
                         f"filename*=UTF-8''{urllib.parse.quote(f.name)}")
        self.end_headers()
        try:
            with open(f, "rb") as quelle:
                while chunk := quelle.read(1 << 20):
                    self.wfile.write(chunk)
            self.wfile.flush()
        except OSError:  # Verbindung abgebrochen – Datei bleibt zum Abholen liegen
            self.close_connection = True
            return
        SENT.mkdir(parents=True, exist_ok=True)
        ziel = frei_in(SENT, f.name)
        f.rename(ziel)
        subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", N,
                          "Vom iPhone abgeholt", ziel.name, str(SENT), "cloud-upload",
                          abhol_meldung_id(f.name)])

    def _clipboard_empfangen(self):
        laenge = int(self.headers.get("Content-Length", 0))
        if laenge > MAX_CLIP:
            self.close_connection = True
            return self._antwort(413)
        daten = self.rfile.read(laenge)
        typ = (self.headers.get("Content-Type") or "text/plain").split(";")[0].strip().lower()
        if zwischenablage_setzen(daten, typ):
            melden("Zwischenablage vom iPhone", vorschau(daten, typ))
            self._antwort(200, b"ok")
        else:
            melden("Zwischenablage fehlgeschlagen", "wl-copy bzw. xclip nicht verfügbar")
            self._antwort(500)

    # --- Dateien ------------------------------------------------------------
    def do_POST(self):
        if not self._token_ok():
            return
        if self._pfad() == "/clipboard":
            return self._clipboard_empfangen()

        name = os.path.basename(urllib.parse.unquote(self.headers.get("X-Filename") or "")) or "Datei"
        if name.startswith("."):
            name = "Datei" + name
        DIR.mkdir(parents=True, exist_ok=True)
        ziel = freier_name(name)

        nid = subprocess.run(["notify-send", "-p", "-i", ICON_DOWN, "Wird vom iPhone empfangen …", ziel.name],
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
            subprocess.run(["notify-send", "-r", nid, "-i", ICON_DOWN, "Empfang abgebrochen", ziel.name])
            return self._antwort(400)

        # Fehlende Endung ergänzen; Office-Dateien, die als .zip ankommen, korrigieren
        suffix = pathlib.Path(name).suffix.lower()
        if not suffix or suffix == ".zip":
            typ = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            endung = endung_raten(tmp, typ)
            if endung and endung != suffix:
                stamm = pathlib.Path(name).stem if suffix else name
                ziel = freier_name(stamm + endung)
        tmp.rename(ziel)
        subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", N,
                          "Vom iPhone empfangen", ziel.name, str(DIR), "cloud-download", nid,
                          str(ziel)])
        self._antwort(200, b"ok")

    def log_message(self, *args):
        pass


class DualStackServer(http.server.ThreadingHTTPServer):
    """Lauscht auf allen Adressen (IPv4 und IPv6) – nötig, weil iPhone-Hotspots
    oft nur IPv6 anbieten. Wer rein darf, entscheidet zugang_erlaubt()."""
    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


if __name__ == "__main__":
    if HOTSPOT:
        try:
            server = DualStackServer(("::", PORT), Handler)
        except OSError:  # IPv6 im System abgeschaltet
            server = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
        server.serve_forever()
    else:
        http.server.ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
