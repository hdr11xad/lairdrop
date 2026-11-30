# lairdrop

**L**inux-**AirDrop**: ein eigenes „AirDrop“ zwischen einem Linux-Laptop (Fedora/GNOME) und einem iPhone –
über [Tailscale](https://tailscale.com), also in jedem Netz (auch in eduroam oder
unterwegs), Ende-zu-Ende verschlüsselt und mit Benachrichtigungen in GNOME.

```
~/Send/
├── iPhone/    ← Datei hier ablegen = wird ans iPhone geschickt
├── Receive/   ← hier landet alles vom iPhone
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

**iPhone → Laptop**
- Teilen → Kurzbefehl **„An fedora senden“** (siehe unten).
- Benachrichtigung „Wird vom iPhone empfangen …“ wechselt zu „Vom iPhone empfangen“;
  ein Klick öffnet `Receive`.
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
| `bin/iphone-upload-server.py` | Kleiner HTTP-Empfang, lauscht **nur auf der Tailscale-IP**; Ziel des iPhone-Kurzbefehls |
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

## iPhone: Kurzbefehl einrichten

1. Kurzbefehle-App → neuer Kurzbefehl, z. B. „An fedora senden“.
2. Erste Zeile: **Eingabe von Share-Sheet erhalten**;
   „Wenn es keine Eingabe gibt“ → *Anfordern* → *Dateien*.
3. Aktion **Inhalte von URL abrufen**:
   - URL: `http://<LAPTOP_IP>:8765/` (Wert aus der Ausgabe von `install.sh`)
   - Methode: **POST**
   - Header `X-Token` = Inhalt von `~/.config/iphone-drop/token`
   - Header `X-Filename` = *Kurzbefehl-Eingabe* → **Name**, dann `.`, dann
     *Kurzbefehl-Eingabe* → **Dateierweiterung** (also `Name.Dateierweiterung`).
     Fehlt die Endung, ergänzt der Empfangsdienst sie anhand des Inhalts.
   - Anforderungstext: **Datei** → *Kurzbefehl-Eingabe*
4. Im Teilen-Menü: ganz unten *Aktionen bearbeiten* → Kurzbefehl zu den Favoriten.

Mehrere Dateien auf einmal: „Wiederholen mit jedem Objekt in Kurzbefehl-Eingabe“
um die URL-Aktion legen und *Kurzbefehl-Eingabe* durch *Wiederholungsobjekt* ersetzen.

Den Token aufs iPhone bekommen:
`cp ~/.config/iphone-drop/token ~/Send/iPhone/token.txt` – danach in der Dateien-App
kopieren und die Datei auf beiden Geräten löschen.

### Kurzbefehle für die Zwischenablage

**„Zwischenablage an Laptop“**
1. Aktion **Zwischenablage abrufen**
2. Aktion **Text** mit der Variable *Zwischenablage* – wandelt formatierten Text
   in reinen Text um (sonst kommt RTF-Code an)
3. Aktion **Inhalte von URL abrufen**: URL `http://<LAPTOP_IP>:8765/clipboard`,
   Methode **POST**, Header `X-Token`, Anforderungstext **Datei** → *Text*

**„Zwischenablage vom Laptop“**
1. Aktion **Inhalte von URL abrufen**: URL `http://<LAPTOP_IP>:8765/clipboard`,
   Methode **GET**, Header `X-Token`
2. Aktion **In Zwischenablage kopieren** → *Inhalte von URL*
   (bei GET bleibt der Anforderungstext leer)

Auslösen per Rückseite: Einstellungen → Bedienungshilfen → Tippen →
*Auf Rückseite tippen* → z. B. Doppeltippen / Dreifachtippen → Kurzbefehl wählen.

Für große Inhalte: Einstellungen → Apps → Kurzbefehle → Erweitert →
**Teilen großer Datenmengen erlauben**, sonst fragt iOS jedes Mal nach.

**Tailscale-App → Einstellungen → VPN On Demand:** einschalten, *Wi-Fi* und
*Cellular* auf **Always**. Dann ist das VPN immer verbunden.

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
| Zwischenablage kommt nicht an / ist leer | `sudo dnf install wl-clipboard xclip`, dann `systemctl --user restart iphone-upload` |

## Sicherheit

- Der gesamte Verkehr läuft durch den WireGuard-Tunnel von Tailscale und ist
  Ende-zu-Ende verschlüsselt – auch die HTTP-Anfrage des Kurzbefehls.
- Der Empfangsdienst lauscht ausschließlich auf der Tailscale-IP, ist also aus dem
  lokalen WLAN nicht erreichbar, und nimmt nur Anfragen mit gültigem Token an.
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
