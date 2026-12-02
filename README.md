# lairdrop

**L**inux-**AirDrop**: ein eigenes „AirDrop“ zwischen einem Linux-Laptop (Fedora/GNOME) und einem iPhone –
über [Tailscale](https://tailscale.com), also in jedem Netz (auch in eduroam oder
unterwegs), Ende-zu-Ende verschlüsselt und mit Benachrichtigungen in GNOME.

```
~/Send/
├── iPhone/    ← Datei hier ablegen = wird ans iPhone geschickt
├── Receive/   ← hier landet alles vom iPhone
├── Abholen/   ← nur am iPhone-Hotspot: große Dateien, die das iPhone direkt abholt
└── Sent/      ← hierhin wird Verschicktes verschoben
```

## Funktionen

**Laptop → iPhone**
- Datei in `~/Send/iPhone` legen, in Nautilus **Strg+Ü** drücken oder
  Rechtsklick → **„An iPhone senden“** (Original bleibt, es wird kopiert).
- Benachrichtigung „Wird an iPhone gesendet …“ wechselt zu „An iPhone gesendet“;
  ein Klick öffnet `Sent`.
- Ist das iPhone nicht erreichbar, wird jede Minute erneut versucht.
- Auf dem iPhone landen die Dateien in der Dateien-App unter *Tailscale*.
- Am eigenen iPhone-Hotspot (optional): große Dateien warten in `Abholen`, und
  der Kurzbefehl **„Vom Laptop holen“** holt sie direkt ab – Fotos/Videos in
  die Fotos-App, der Rest in die Dateien-App (siehe *Direkt im iPhone-Hotspot*).

**iPhone → Laptop**
- Teilen → Kurzbefehl **„An Laptop senden“** (siehe unten).
- Benachrichtigung „Wird vom iPhone empfangen …“ wechselt zu „Vom iPhone empfangen“;
  ein Klick darauf öffnet die **Datei**, dazu gibt es die Knöpfe **„Öffnen“** und
  **„Im Ordner zeigen“** (öffnet `Receive` mit markierter Datei).
- Funktioniert auch, wenn die Tailscale-App nicht geöffnet ist – nur das VPN muss an sein.
- Taildrop über die Tailscale-App im Teilen-Menü funktioniert zusätzlich.

**Zwischenablage**
- iPhone → Laptop: Kurzbefehl „Zwischenablage an Laptop“ – der Text liegt sofort
  in der Zwischenablage des Laptops (Strg+V).
- Laptop → iPhone: Kurzbefehl „Zwischenablage vom Laptop“ holt den aktuellen Inhalt
  und setzt ihn als Zwischenablage auf dem iPhone.
- Tipp: beide per *Auf Rückseite tippen* auslösen (siehe unten).

Icons: `cloud-upload` / `cloud-download` / `edit-paste` aus Papirus-Dark (Fallback: Systemthema).

## Aufbau

| Teil | Aufgabe |
|---|---|
| `bin/send-to-iphone.sh` | Schickt alles aus `iPhone/` per `tailscale file cp` und verschiebt es nach `Sent/` |
| `systemd/send-to-iphone.path` | Startet das Sende-Skript, sobald `iPhone/` nicht leer ist |
| `bin/iphone-upload-server.py` | Kleiner HTTP-Empfang, nimmt **nur über Tailscale** an (optional zusätzlich im iPhone-Hotspot); Ziel des iPhone-Kurzbefehls |
| `bin/receive-from-iphone.sh` | Holt per Taildrop gesendete Dateien ab (`tailscale file get --wait`) |
| `bin/notify-open.sh` | Klickbare Benachrichtigung, die einen Ordner öffnet; kann ältere Meldungen ersetzen |
| `bin/papirus-icon.sh` | Sucht ein Icon in Papirus-Dark |
| `nautilus/` | Skript für Strg+Ü und Eintrag im Rechtsklick-Menü |

## Voraussetzungen

- Fedora mit GNOME (andere Distributionen mit systemd und Nautilus sollten auch gehen)
- Tailscale auf Laptop und iPhone, beide im selben Tailnet
- `wl-clipboard` (Zwischenablage; `xclip` als Fallback)
- optional: `papirus-icon-theme` (für die Icons), `nautilus-python` (für den Menüeintrag)

## Installation

```bash
git clone https://github.com/hdr11xad/lairdrop.git
cd lairdrop
./install.sh
```

Das Skript
- erkennt die Tailscale-IP des Laptops und den Namen des iPhones und schreibt
  `~/.config/iphone-drop/config`,
- erzeugt einen Zugangsschlüssel in `~/.config/iphone-drop/token`,
- installiert Skripte, systemd-Units und die Nautilus-Integration und startet die Dienste.

Es kann jederzeit erneut ausgeführt werden, z. B. nach einem `git pull`.
Konfiguration und Token bleiben dabei erhalten.

Empfohlen in der Tailscale-Verwaltung (login.tailscale.com → Machines):
bei Laptop und iPhone **Disable key expiry**.

## Für dich anpassen

Alles Persönliche steht an genau zwei Stellen: in der Config auf dem Laptop
und in den Kurzbefehlen auf dem iPhone. Im Code muss nichts geändert werden.

| Wert | Wo herausfinden | Wo eintragen |
|---|---|---|
| Tailscale-IP des Laptops (`LAPTOP-IP`) | `tailscale ip -4` | Config `LAPTOP_IP` (macht `install.sh`) und in jedem Kurzbefehl |
| Tailscale-Name des iPhones | `tailscale file cp --targets` | Config `ZIEL` (macht `install.sh`) |
| Token | `cat ~/.config/iphone-drop/token` – oder als QR-Code fürs iPhone: `tr -d '\n' < ~/.config/iphone-drop/token \| qrencode -t ansiutf8` | in jedem Kurzbefehl als Header `X-Token` |
| Port | Standard `8765` | Config `PORT` und in jedem Kurzbefehl |
| Ordner für Senden/Empfangen | Standard `~/Send` | Config `BASIS`, danach `./install.sh` |
| Hotspot-Verbindung (optional) | `nmcli -t -f NAME connection show --active` am Hotspot | Config `HOTSPOT` |
| Hostname für den Hotspot (optional) | `hostname -s` | Kurzbefehl: `http://HOSTNAME.local:8765/` |
| Ab welcher Größe am Hotspot abgeholt wird (optional) | Standard `20` (MB); `0` = alles abholen | Config `ABHOLEN_AB_MB` |
| Weitere Geräte, z. B. iPad (optional) | `tailscale file cp --targets` | Config `WEITERE_ZIELE="iPad=tailscale-name"`, danach `./install.sh` |

Die Config liegt in `~/.config/iphone-drop/config` (Vorlage:
`config.example`). Nach jeder Änderung:

```bash
systemctl --user restart iphone-upload send-to-iphone.path taildrop-empfang
```

`install.sh` überschreibt eine vorhandene Config und den Token nicht. Ändert
sich die Tailscale-IP (z. B. nach Neuanmeldung des Laptops im Tailnet),
`LAPTOP_IP` in der Config und die URLs in den Kurzbefehlen anpassen.

### Mehrere Apple-Geräte (z. B. iPhone und iPad)

Ans iPhone (`ZIEL`) sendet der Laptop über `~/Send/iPhone`. Für jedes weitere
Gerät kommt ein Eintrag in `WEITERE_ZIELE` – Name (wird zum Ordnernamen) und
Tailscale-Name, mehrere mit Leerzeichen getrennt:

```bash
WEITERE_ZIELE="iPad=ipad-von-anna"
```

Danach `./install.sh` erneut ausführen. Es entstehen `~/Send/iPad` und in
Nautilus „An iPad senden“ (Rechtsklick; Strg+Ü bleibt fürs iPhone). Dateien
dort gehen per Taildrop ans iPad. Abholen am Hotspot gibt es nur fürs iPhone
(`ZIEL`) – dessen Hotspot ist gemeint. Senden *an* den Laptop, die
Zwischenablage und „Vom Laptop holen“ funktionieren auf jedem Gerät mit
denselben Kurzbefehlen.

### Auf einem weiteren Laptop (andere Person)

- **Eigener Hostname**, bevor Tailscale eingerichtet wird – sonst heißen zwei
  Laptops `fedora`, und `fedora.local` und die Tailscale-Namen kollidieren:
  `sudo hostnamectl hostname anna-laptop`
- **Tailscale:** Am einfachsten bekommt die Person ein **eigenes
  Tailscale-Konto** (eigenes Tailnet) und meldet Laptop, iPhone und iPad damit
  an – getrennt von deinen Geräten. Alternativ im eigenen Tailnet als
  Nutzerin einladen (Admin-Konsole → Users → Invite). In beiden Fällen gilt:
  alle ihre Geräte mit *ihrem* Konto anmelden – Taildrop schickt nur zwischen
  Geräten desselben Kontos.
- **lairdrop** wie unter *Installation*. Jeder Laptop bekommt seinen eigenen
  Token; die Kurzbefehle auf ihren Geräten brauchen ihre Laptop-IP, ihren
  Token und ihren Hostnamen.
- **Kurzbefehle übertragen:** In der Kurzbefehle-App lange auf einen
  Kurzbefehl drücken → Teilen → AirDrop an ihr iPhone/iPad. Danach dort IP,
  Hostname und Token ersetzen. (Nicht als öffentlichen iCloud-Link teilen –
  der Token steckt darin, siehe unten.)
- **iPad:** Es gibt kein „Auf Rückseite tippen“ – „Vom Laptop holen“ ins
  Kontrollzentrum oder als Widget legen.

## iPhone-Kurzbefehle erstellen

Es gibt drei Kurzbefehle (für den iPhone-Hotspot optional einen vierten,
siehe *Direkt im iPhone-Hotspot*). Alle sprechen den Empfangsdienst des Laptops über
Tailscale an und brauchen dieselben zwei Werte:

- **Laptop-IP:** `tailscale ip -4` auf dem Laptop (wird auch von `install.sh` angezeigt)
- **Token:** Inhalt von `~/.config/iphone-drop/token`

Den Token aufs iPhone bekommen:
`cp ~/.config/iphone-drop/token ~/Send/iPhone/token.txt` – auf dem iPhone in der
Dateien-App öffnen, kopieren und die Datei danach auf beiden Geräten löschen.

### 1. „An Laptop senden“ (Dateien, Fotos, Dokumente)

1. Kurzbefehle-App → **+** → Namen vergeben, z. B. „An Laptop senden“.
2. Unten auf **(i)** → **Im Share-Sheet anzeigen** einschalten.
3. Die erste Zeile lautet dann „*Apps und … von Share-Sheet erhalten*“.
   Bei „Wenn es keine Eingabe gibt“ → **Anfordern** → **Dateien**.
4. Aktion **Inhalte von URL abrufen** hinzufügen und aufklappen:
   - URL: `http://LAPTOP-IP:8765/`
   - Methode: **POST**
   - Header hinzufügen („neue Überschrift hinzufügen“):
     - `X-Token` → Token einfügen
     - `X-Filename` → Variable *Kurzbefehl-Eingabe* → antippen → **Name**,
       dahinter einen Punkt `.`, dann noch einmal *Kurzbefehl-Eingabe* →
       **Dateierweiterung** (ergibt `Name.Dateierweiterung`)
   - Anforderungstext (Haupttext): **Datei** → *Kurzbefehl-Eingabe*
5. Im Teilen-Menü ganz nach unten → **Aktionen bearbeiten** → Kurzbefehl mit **+**
   zu den Favoriten hinzufügen und nach oben ziehen.

Mehrere Dateien auf einmal: Aktion **Wiederholen mit jedem Objekt in
Kurzbefehl-Eingabe** einfügen, „Inhalte von URL abrufen“ hineinziehen und dort
überall *Kurzbefehl-Eingabe* durch *Wiederholungsobjekt* ersetzen.

### 2. „Zwischenablage an Laptop“

1. Neuer Kurzbefehl, Name z. B. „Zwischenablage an Laptop“.
2. Aktion **Zwischenablage abrufen**.
3. Aktion **Text** → ins Feld die Variable *Zwischenablage* einsetzen.
   Das wandelt formatierten Text in reinen Text um – sonst kommt RTF-Code an.
4. Aktion **Inhalte von URL abrufen**:
   - URL: `http://LAPTOP-IP:8765/clipboard`
   - Methode: **POST**
   - Header `X-Token` → Token
   - Anforderungstext: **Datei** → *Text*

### 3. „Zwischenablage vom Laptop“

1. Neuer Kurzbefehl, Name z. B. „Zwischenablage vom Laptop“.
2. Aktion **Inhalte von URL abrufen**:
   - URL: `http://LAPTOP-IP:8765/clipboard`
   - Methode: **GET** (kein Anforderungstext nötig)
   - Header `X-Token` → Token
3. Aktion **In Zwischenablage kopieren** → *Inhalte von URL*.

Tipp: Am schnellsten geht es, den ersten Kurzbefehl zu **duplizieren** – dann
sind Token und IP schon eingetragen.

### Einstellungen auf dem iPhone

- **Schnell auslösen:** Einstellungen → Bedienungshilfen → Tippen →
  **Auf Rückseite tippen** → z. B. Doppeltippen = „Zwischenablage vom Laptop“,
  Dreimal tippen = „Zwischenablage an Laptop“. Alternativ Aktionstaste,
  Kontrollzentrum (**+** → Steuerelement hinzufügen → Kurzbefehl) oder Widget.
- **Keine Nachfrage bei großen Dateien:** Einstellungen → Apps → Kurzbefehle →
  Erweitert → **Teilen großer Datenmengen erlauben**. Bei der ersten Ausführung
  **Immer erlauben** wählen.
- **VPN immer verbunden:** Tailscale-App → Einstellungen → **VPN On Demand**
  einschalten, *Wi-Fi* und *Cellular* auf **Always**.

### Direkt im iPhone-Hotspot (optional)

Hängt der Laptop am Hotspot des eigenen iPhones, kommt Tailscale oft nicht
direkt durch und schickt alles über ein Relay (`tailscale status` zeigt dann
z. B. `relay "fra"`). Jede Datei geht so zweimal durchs Mobilfunknetz: langsam
und mit doppeltem Datenvolumen. Mit der Option `HOTSPOT` nimmt der
Empfangsdienst im Hotspot Anfragen auch direkt an, und der Kurzbefehl wählt
den Weg automatisch:

| Situation | Weg |
|---|---|
| Laptop am iPhone-Hotspot | direkt über `HOSTNAME.local` |
| Beide im selben WLAN | Tailscale – verbindet dort selbst direkt |
| Alles andere (unterwegs, eduroam …) | Tailscale, notfalls über Relay |

**Laptop einrichten**

1. Laptop mit dem iPhone-Hotspot verbinden und den Verbindungsnamen anzeigen:
   ```bash
   nmcli -t -f NAME connection show --active
   ```
2. Den Namen in `~/.config/iphone-drop/config` eintragen, z. B.
   `HOTSPOT="iPhone von Alex"`, dann
   `systemctl --user restart iphone-upload`.
3. Test: auf dem iPhone in Safari `http://HOSTNAME.local:8765/` öffnen
   (`HOSTNAME` = Ausgabe von `hostname -s`). Eine leere Seite heißt:
   erreichbar. „Verbindung nicht möglich“ heißt: nicht erreichbar.

**Kurzbefehl „An Laptop senden“ erweitern**

Direkt nach der ersten Zeile („… von Share-Sheet erhalten“) einfügen:

```
Inhalte von URL abrufen   http://LAPTOP-IP:8765/netz   (GET, Header X-Token)
Wenn  Inhalte von URL  ist  hotspot
    Text: http://HOSTNAME.local:8765/
Sonst
    Text: http://LAPTOP-IP:8765/
Ende
Inhalte von URL abrufen   URL: Wenn-Ergebnis   (POST, wie bisher)
```

1. Aktion **Inhalte von URL abrufen** hinzufügen und unter die erste Zeile
   ziehen: URL `http://LAPTOP-IP:8765/netz`, Methode **GET**, Header
   `X-Token` → Token. Kein Anforderungstext – bei POST würde der Laptop die
   Anfrage als Datei speichern.
2. Aktion **Wenn** darunter: *Inhalte von URL* **ist** `hotspot`.
3. Zwischen **Wenn** und **Sonst** eine Aktion **Text** mit
   `http://HOSTNAME.local:8765/`, zwischen **Sonst** und **Ende** eine
   Aktion **Text** mit `http://LAPTOP-IP:8765/`.
4. In der bestehenden POST-Aktion (jetzt unter **Ende**) die URL löschen und
   die Variable **Wenn-Ergebnis** einsetzen.
5. Beim ersten Senden zweimal **Immer erlauben** (Tailscale-IP und `.local`).

Prüfen, welchen Weg eine Datei genommen hat – direkt nach dem Senden:
```bash
ss -tan | grep 8765
```
Eine IPv6-Adresse (`[2a…]`) als Gegenstelle heißt direkt über den Hotspot,
`100.…` heißt über Tailscale. Die kurze Abfrage an `/netz` läuft immer über
Tailscale.

Die Zwischenablage-Kurzbefehle muss man nicht umbauen – bei ein paar Bytes
fällt der Umweg nicht ins Gewicht.

**Laptop → iPhone am Hotspot: Kurzbefehl „Vom Laptop holen“**

Taildrop (`tailscale file cp`) nimmt am Hotspot ebenfalls den Relay-Umweg, und
ein iPhone kann Dateien nur dann direkt annehmen, wenn ein Kurzbefehl sie
abholt. Deshalb: Hängt der Laptop am Hotspot, gehen kleine Dateien weiter
automatisch per Taildrop raus; Dateien ab `ABHOLEN_AB_MB` (Standard 20 MB)
wandern nach `~/Send/Abholen`, und eine Meldung „Wartet aufs Abholen“
erscheint. Ein Tipp auf dem iPhone holt sie direkt ab. Mit `ABHOLEN_AB_MB=0`
wartet am Hotspot jede Datei aufs Abholen – dann geht dort nichts mehr über
den Relay.

```
Inhalte von URL abrufen   http://LAPTOP-IP:8765/netz   (GET, Header X-Token)
Wenn  Inhalte von URL  ist  hotspot
    Text: http://HOSTNAME.local:8765/
Sonst
    Text: http://LAPTOP-IP:8765/
Ende
Variable festlegen   Basis  =  Wenn-Ergebnis
Inhalte von URL abrufen   [Basis]abholen/medien            (GET, X-Token)
Wiederholen  [Inhalte von URL]  mal
    Inhalte von URL abrufen   [Basis]abholen/medien/naechste    (GET, X-Token)
    In Fotoalbum sichern   [Inhalte von URL]
Ende
Inhalte von URL abrufen   [Basis]abholen/dateien           (GET, X-Token)
Wiederholen  [Inhalte von URL]  mal
    Inhalte von URL abrufen   [Basis]abholen/dateien/naechste   (GET, X-Token)
    Datei sichern   [Inhalte von URL]   (Ordner z. B. „lairdrop“, nicht nachfragen)
Ende
```

1. Neuer Kurzbefehl „Vom Laptop holen“. Am schnellsten: in „An Laptop senden“
   den `/netz`-Block (Abfrage, Wenn, Sonst, Ende) auswählen, kopieren und hier
   einfügen.
2. Aktion **Variable festlegen**: Name `Basis`, Wert *Wenn-Ergebnis*.
3. **Inhalte von URL abrufen**: URL = Variable *Basis*, direkt dahinter
   `abholen/medien` tippen; Methode GET; Header `X-Token`. Die Antwort ist die
   Anzahl wartender Fotos/Videos.
4. **Wiederholen** – als Anzahl *Inhalte von URL* (die Antwort aus Schritt 3).
   Darin: **Inhalte von URL abrufen** mit `[Basis]abholen/medien/naechste`
   (GET, `X-Token`) und **In Fotoalbum sichern**.
5. Schritte 3–4 noch einmal mit `dateien` statt `medien`, und statt „In
   Fotoalbum sichern“ die Aktion **Datei sichern**: „Fragen, wo gesichert
   werden soll“ aus, einen Ordner wählen (z. B. *Auf meinem iPhone →
   lairdrop*).
6. Bequem auslösen, z. B. per **Auf Rückseite tippen** (Einstellungen →
   Bedienungshilfen → Tippen → Auf Rückseite tippen → Doppeltippen). Ist das
   schon belegt, die Zwischenablage auf Dreimal tippen legen – oder
   Aktionstaste, Kontrollzentrum, Widget.

Jede abgeholte Datei wandert auf dem Laptop nach `Sent`, die Meldung wechselt
zu „Vom iPhone abgeholt“. Bricht eine Übertragung ab, bleibt die Datei in
`Abholen` liegen. Was dort wartet, kann man auch unterwegs abholen – dann eben
über Tailscale.

Sehr große Dateien (mehrere GB): „Inhalte von URL abrufen“ hält die Datei im
Kurzbefehl, und iOS begrenzt Speicher und Laufzeit von Kurzbefehlen – vor
allem im Hintergrund. Erst mit 1–3 GB testen; bricht es ab, bleibt die Datei
in `Abholen`.

**Was jetzt noch über Mobilfunk läuft**

| Fall | Mobilfunk? |
|---|---|
| Laptop am Hotspot, iPhone → Laptop | nein (direkt) |
| Laptop am Hotspot, Laptop → iPhone ab `ABHOLEN_AB_MB` | nein (Abholen) |
| Laptop am Hotspot, Laptop → iPhone darunter | ja, Taildrop über Relay – doppelt gezählt; mit `ABHOLEN_AB_MB=0` nicht mehr |
| Laptop am Hotspot, `/netz`-Abfrage, Zwischenablage | ja, ein paar KB |
| iPhone im Mobilfunk, Laptop woanders | ja, einfach gezählt – unvermeidbar, siehe Warnung unten |

**Warnung vor mobilen Daten (Kurzbefehl)**

Der Laptop kann nicht erkennen, ob das iPhone unterwegs im WLAN oder im
Mobilfunk hängt – das iPhone schon. In „An Laptop senden“ (und genauso in
„Vom Laptop holen“) direkt nach `Ende` des `/netz`-Blocks einfügen:

```
Netzwerkdetails abrufen   WLAN → Netzwerkname
Wenn  alle Bedingungen zutreffen:
      Netzwerkdetails  hat keinen Wert
      Inhalte von URL (/netz)  ist nicht  hotspot
    Warnung anzeigen  „Über mobile Daten senden?“   (Abbrechen-Taste an)
Ende
```

Ohne WLAN-Namen ist das iPhone im Mobilfunk. Ist es selbst der Hotspot, hat es
ebenfalls keinen WLAN-Namen – deshalb die zweite Bedingung. Tippt man in der
Warnung auf **Abbrechen**, stoppt der Kurzbefehl; nichts wird übertragen.

Viele iPhone-Hotspots bieten nur IPv6 an; der Dienst lauscht deshalb bei
gesetztem `HOTSPOT` auf IPv4 und IPv6, weist aber alles ab, was weder über
Tailscale noch über die gerade aktive Hotspot-Verbindung kommt (Protokoll:
`journalctl --user -u iphone-upload`).

### Kurzbefehle teilen – Vorsicht

Ein geteilter Kurzbefehl (iCloud-Link oder Datei) enthält **alle eingetragenen
Werte, auch den Token**. Nur bereinigte Kopien teilen: Kurzbefehl duplizieren,
Token und IP durch Platzhalter ersetzen und unter **(i) → Beim Import
einrichten** Importfragen für URL und Token anlegen. Wurde ein Kurzbefehl mit
echtem Token geteilt: Freigabe beenden und einen neuen Token erzeugen
(`openssl rand -hex 16 > ~/.config/iphone-drop/token`, danach
`systemctl --user restart iphone-upload` und den Token in den eigenen
Kurzbefehlen ersetzen).

## Windows

Unter Windows ist ein Teil schon eingebaut, der Rest lässt sich mit einem
kleinen Python-Skript nachbauen. Die iPhone-Kurzbefehle sind dieselben – nur
mit der Tailscale-IP des Windows-PCs.

> Der Windows-Teil ist nicht auf echter Windows-Hardware getestet; die
> Programmlogik wurde unter Linux mit einer nachgebildeten PowerShell geprüft.

### 1. Tailscale installieren

Tailscale für Windows von tailscale.com installieren und mit demselben Konto
anmelden wie iPhone und Laptop. In der Verwaltung (login.tailscale.com →
Settings → General) muss **Send Files** eingeschaltet sein.

### 2. Dateien senden und empfangen (Taildrop, eingebaut)

- **PC → iPhone:** Rechtsklick auf Dateien → **Send with Tailscale…** → iPhone wählen.
- **iPhone → PC per Tailscale-App:** Dateien landen in der Regel im Ordner
  *Downloads*.

Optional ein Eintrag unter **Senden an**, der ohne Auswahl direkt ans iPhone
schickt: `Win+R` → `shell:sendto` → neue Datei `An iPhone senden.cmd`
(`IPHONE-NAME` = Name aus `tailscale status`):

```bat
@echo off
for %%F in (%*) do "%ProgramFiles%\Tailscale\tailscale.exe" file cp "%%~F" IPHONE-NAME:
```

### 3. Empfangsdienst für die Kurzbefehle (Dateien + Zwischenablage)

1. **Python** von python.org installieren (Häkchen bei „Add python.exe to PATH“).
   Für Benachrichtigungen mit Klick auf den Ordner zusätzlich:
   ```powershell
   pip install win11toast
   ```
2. **Token erzeugen** (PowerShell):
   ```powershell
   mkdir "$env:APPDATA\lairdrop" -Force
   python -c "import secrets; print(secrets.token_hex(16))" | Set-Content -Encoding ascii "$env:APPDATA\lairdrop\token.txt"
   Get-Content "$env:APPDATA\lairdrop\token.txt"
   ```
3. **Skript anlegen**, z. B. als `%APPDATA%\lairdrop\lairdrop-win.py`, und oben
   `HOST` auf die Tailscale-IP des PCs setzen (`tailscale ip -4`):

<details>
<summary><code>lairdrop-win.py</code> anzeigen</summary>

```python
"""lairdrop – Empfangsdienst für Windows.

Nimmt Dateien und Zwischenablage von den iPhone-Kurzbefehlen an.
Lauscht nur auf der Tailscale-IP; jede Anfrage braucht den Header X-Token.
"""
import http.server
import mimetypes
import os
import pathlib
import subprocess
import threading
import urllib.parse
import zipfile

# --- Anpassen ---------------------------------------------------------------
HOST = "100.64.0.1"          # Tailscale-IP dieses PCs:  tailscale ip -4
PORT = 8765
# ----------------------------------------------------------------------------

CONF = pathlib.Path(os.environ.get("APPDATA", pathlib.Path.home())) / "lairdrop"
TOKEN = (CONF / "token.txt").read_text().strip()
DIR = pathlib.Path.home() / "Downloads" / "lairdrop"
MAX_CLIP = 50 * 1024 * 1024
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PS = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]

try:
    from win11toast import toast  # pip install win11toast
except ImportError:
    toast = None


def melden(titel, text, ordner=None):
    """Windows-Benachrichtigung; ein Klick öffnet den Ordner."""
    if toast is None:
        return
    kw = {"on_click": ordner.as_uri()} if ordner else {}
    threading.Thread(target=toast, args=(titel, text), kwargs=kw, daemon=True).start()


def vorschau(daten):
    text = daten.decode("utf-8", errors="replace").strip().replace("\n", " ⏎ ")
    return text[:80] + ("…" if len(text) > 80 else "") or "(leer)"


def zwischenablage_lesen():
    befehl = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"
    r = subprocess.run(PS + [befehl], capture_output=True, creationflags=NOWIN)
    return r.stdout.rstrip(b"\r\n") if r.returncode == 0 else b""


def zwischenablage_setzen(daten):
    befehl = "[Console]::InputEncoding=[Text.Encoding]::UTF8; Set-Clipboard -Value ([Console]::In.ReadToEnd())"
    r = subprocess.run(PS + [befehl], input=daten, capture_output=True, creationflags=NOWIN)
    return r.returncode == 0


SIGNATUREN = (
    (0, b"%PDF", ".pdf"), (0, b"\xff\xd8\xff", ".jpg"), (0, b"\x89PNG", ".png"),
    (0, b"GIF8", ".gif"), (4, b"ftypheic", ".heic"), (4, b"ftypheix", ".heic"),
    (4, b"ftypmif1", ".heic"), (4, b"ftypqt", ".mov"), (4, b"ftypisom", ".mp4"),
    (4, b"ftypmp4", ".mp4"), (4, b"ftypM4A", ".m4a"), (0, b"ID3", ".mp3"),
    (0, b"{\\rtf", ".rtf"),
)


def endung_raten(pfad, typ):
    if zipfile.is_zipfile(pfad):
        with zipfile.ZipFile(pfad) as z:
            namen = z.namelist()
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


def freier_name(name):
    ziel = DIR / name
    stamm, endung = pathlib.Path(name).stem, pathlib.Path(name).suffix
    i = 1
    while ziel.exists():
        ziel = DIR / f"{stamm} ({i}){endung}"
        i += 1
    return ziel


class Handler(http.server.BaseHTTPRequestHandler):
    def _antwort(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _token_ok(self):
        if self.headers.get("X-Token") != TOKEN:
            self.close_connection = True
            self._antwort(403)
            return False
        return True

    def _pfad(self):
        return urllib.parse.urlparse(self.path).path.rstrip("/") or "/"

    def do_GET(self):
        if not self._token_ok():
            return
        if self._pfad() != "/clipboard":
            return self._antwort(404)
        daten = zwischenablage_lesen()
        melden("Zwischenablage ans iPhone", vorschau(daten) if daten else "(leer)")
        self._antwort(200, daten)

    def do_POST(self):
        if not self._token_ok():
            return
        laenge = int(self.headers.get("Content-Length", 0))

        if self._pfad() == "/clipboard":
            if laenge > MAX_CLIP:
                self.close_connection = True
                return self._antwort(413)
            daten = self.rfile.read(laenge)
            if zwischenablage_setzen(daten):
                melden("Zwischenablage vom iPhone", vorschau(daten))
                return self._antwort(200, b"ok")
            return self._antwort(500)

        name = os.path.basename(urllib.parse.unquote(self.headers.get("X-Filename") or "")) or "Datei"
        name = "".join("_" if c in '<>:"/\\|?*' else c for c in name)  # unter Windows verboten
        if name.startswith("."):
            name = "Datei" + name
        DIR.mkdir(parents=True, exist_ok=True)
        ziel = freier_name(name)

        rest = laenge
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
            return self._antwort(400)

        suffix = pathlib.Path(name).suffix.lower()
        if not suffix or suffix == ".zip":
            typ = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            endung = endung_raten(tmp, typ)
            if endung and endung != suffix:
                stamm = pathlib.Path(name).stem if suffix else name
                ziel = freier_name(stamm + endung)
        tmp.rename(ziel)
        melden("Vom iPhone empfangen", ziel.name, DIR)
        self._antwort(200, b"ok")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
```

</details>

4. **Firewall öffnen** – nur für Tailscale-Adressen (PowerShell als Administrator):
   ```powershell
   New-NetFirewallRule -DisplayName "lairdrop" -Direction Inbound -Protocol TCP `
     -LocalPort 8765 -RemoteAddress 100.64.0.0/10 -Action Allow
   ```
5. **Testen:** `python "$env:APPDATA\lairdrop\lairdrop-win.py"` starten und vom
   iPhone eine Datei schicken. Sie landet in *Downloads\lairdrop*.
6. **Autostart:** `Win+R` → `shell:startup` → Verknüpfung mit dem Ziel
   ```
   pythonw.exe "%APPDATA%\lairdrop\lairdrop-win.py"
   ```
   anlegen (`pythonw` läuft ohne Konsolenfenster).

Unterschiede zur Linux-Version: Die Zwischenablage überträgt nur Text, es gibt
keinen überwachten Sendeordner (dafür *Send with Tailscale* bzw. *Senden an*)
und keine „Wird empfangen …“-Meldung.

## Fehlersuche

```bash
systemctl --user status send-to-iphone.path iphone-upload.service taildrop-empfang.service
journalctl --user -u send-to-iphone -n 30
journalctl --user -u iphone-upload -n 30
tailscale status
```

| Problem | Lösung |
|---|---|
| „iPhone nicht erreichbar“ | VPN auf dem iPhone an? `tailscale status` zeigt beide Geräte? |
| Kurzbefehl meldet Fehler 403 | Token im Kurzbefehl stimmt nicht mit `~/.config/iphone-drop/token` überein |
| Kurzbefehl erreicht den Laptop nicht | Laptop wach? IP in Kurzbefehl und Config gleich (`tailscale ip -4`)? |
| Kein Eintrag im Rechtsklick-Menü | `sudo dnf install nautilus-python`, dann `nautilus -q` |
| Icons fehlen | Papirus installieren oder in `~/.local/share/icons` ablegen |
| `tailscale file cp` braucht sudo | `sudo tailscale set --operator=$USER` |
| Große Datei kommt am Hotspot nicht an | Sie wartet in `~/Send/Abholen` – auf dem iPhone „Vom Laptop holen“ ausführen |
| Kurzbefehl läuft durch, aber nichts kommt an | Antwort der Aktion antippen bzw. `journalctl --user -u iphone-upload -n 20`: „Token falsch/fehlt“ → Token im Header neu einfügen |
| Im Hotspot nicht erreichbar | `HOTSPOT` exakt wie in `nmcli` geschrieben? `journalctl --user -u iphone-upload` zeigt abgewiesene Anfragen |
| Zwischenablage kommt nicht an / ist leer | `sudo dnf install wl-clipboard xclip`, dann `systemctl --user restart iphone-upload` |

## Sicherheit

- Der gesamte Verkehr läuft durch den WireGuard-Tunnel von Tailscale und ist
  Ende-zu-Ende verschlüsselt – auch die HTTP-Anfrage des Kurzbefehls.
- Der Empfangsdienst lauscht ausschließlich auf der Tailscale-IP, ist also aus dem
  lokalen WLAN nicht erreichbar, und nimmt nur Anfragen mit gültigem Token an.
- Ausnahme, nur wenn `HOTSPOT` gesetzt ist: Im eigenen iPhone-Hotspot nimmt er
  Anfragen auch direkt an. Dieser Weg ist nur durch das WLAN-Passwort des
  Hotspots geschützt, nicht durch Tailscale; den Hotspot-Zweig des Kurzbefehls
  deshalb nur dort benutzen. Aus allen anderen Netzen wird weiter abgewiesen.
- Token und Konfiguration liegen nur lokal (`~/.config/iphone-drop`) und sind per
  `.gitignore` vom Repo ausgeschlossen.
- Wer weitere Personen ins Tailnet einlädt, sollte per ACLs festlegen, wer den
  Laptop erreichen darf.

## Deinstallation

```bash
./uninstall.sh
```

Entfernt Skripte, Units und Nautilus-Integration. Konfiguration, Token und die
`Send`-Ordner mit deinen Dateien bleiben erhalten.
