# Hearth installieren

Kurzanleitung für Jan. Gebaut wird auf dem PC (WSL/Ubuntu), der Pi bekommt ein fertiges Paket und baut daraus nur noch das Container-Image. Alle Befehle laufen in WSL im Ordner `/mnt/d/99_claude-workspace/projects/hearth`.

## 1. PC einmalig vorbereiten

```bash
sudo apt install nodejs npm python3-venv python3-pip   # Node ≥ 20 nötig: node --version
git submodule update --init                             # Werkstatt v1.1.0 nach vendor/styleguides
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && cd ..
cd frontend && npm install && cd ..                     # legt package-lock.json an, bitte mit committen
```

Falls die Ubuntu-Pakete zu altes Node liefern: Node 22 oder 24 LTS von nodejs.org nehmen.

## 2. Lokal ausprobieren

```bash
# Tests
cd backend && .venv/bin/python -m unittest discover -s tests -t . && cd ..

# Variante A: Entwicklung mit Neuladen (zwei Terminals)
cd backend && .venv/bin/uvicorn --factory hearth.app:create_app --port 8091 --reload
cd frontend && npm run dev            # → http://localhost:5173

# Variante B: wie auf dem Pi (ein Prozess)
cd frontend && npm run build && cd ../backend
.venv/bin/uvicorn --factory hearth.app:create_app --port 8091   # → http://localhost:8091
```

Lokale Daten landen in `hearth/daten/hearth.db` (nicht im Git). API-Doku: http://localhost:8091/api/docs

## 3. Pi vorbereiten (einmalig)

Podman 4.3.1 ist schon da. Für rootless Container fehlen evtl. noch zwei Pakete:

```bash
ssh pi 'apt install -y uidmap slirp4netns && podman --version'
```

## 4. Aufspielen

```bash
./deploy/aufspielen.sh
```

Das Skript baut das Frontend, führt die Tests aus, packt `dist/hearth-<version>.tar.gz`, kopiert es auf den Pi und dort:

1. beim ersten Mal `deploy/pi/einrichten.sh`: Benutzer `hearth` (rootless Podman, Linger), Ordner `/opt/hearth/{daten,sicherung,releases}`, `/opt/hearth/hearth.env` (Rechte 600, noch ohne Geheimnisse)
2. `deploy/pi/aktualisieren.sh` als `hearth`: Image bauen (beim ersten Mal einige Minuten, lädt `python:3.13-slim`), Datenbank sichern, Container anlegen, Unit per `podman generate systemd --new` nach `~hearth/.config/systemd/user/hearth.service`, starten, warten bis `/api/kern/status` antwortet

Danach: **http://192.168.178.28:8091**

## 5. Auf Handy und Tablet

Im Heimnetz `http://192.168.178.28:8091` in Chrome öffnen → Menü (⋮) → „Zum Startbildschirm hinzufügen“. Beim ersten Öffnen „Wer bist du?“ wählen, das merkt sich jedes Gerät.

Ohne HTTPS gibt es keine echte App-Installation, keinen Offline-Modus und keine Benachrichtigungen (Entscheidung V1). Die Verknüpfung öffnet Hearth im Browser.

## 5a. Kalender einrichten (ab 0.4.0)

Die privaten iCal-Adressen sind geheim (wer sie kennt, sieht alle Termine). Sie stehen deshalb **nur** auf dem Pi in `/opt/hearth/hearth.env`, nie im Repo, nie im Chat.

1. Adresse holen: Google Kalender im Browser → ⚙ Einstellungen → links den Kalender wählen → „Kalender integrieren“ → **„Privatadresse im iCal-Format“** kopieren (endet auf `/basic.ics`). Für jeden Kalender wiederholen.
2. Auf dem Pi eintragen:
   ```bash
   ssh pi
   nano /opt/hearth/hearth.env
   ```
   je Kalender eine Zeile, ohne Anführungszeichen und ohne Leerzeichen um das `=`:
   ```
   HEARTH_ICAL_FAMILIE=https://calendar.google.com/calendar/ical/…/basic.ics
   HEARTH_ICAL_JAN=https://…
   HEARTH_ICAL_JULIA=https://…
   HEARTH_ICAL_GEBURTSTAGE=https://…
   ```
   `JAN`/`JULIA` bekommen Name und Farbe des Profils, `GEBURTSTAGE` wird als Geburtstagskalender gezeigt, jede weitere Kennung (z. B. `HEARTH_ICAL_SCHULE`) ist ein zusätzlicher Kalender; Anzeigename optional mit `HEARTH_ICAL_SCHULE_NAME=Schule & Kita`. Speichern mit Strg+O, Enter, Strg+X. Rechte bleiben 600 (`ls -l /opt/hearth/hearth.env` zeigt `-rw------- hearth hearth`).
3. Hearth neu starten: `./deploy/aufspielen.sh` aus WSL, oder auf dem Pi als `hearth` `systemctl --user restart hearth`.
4. In Hearth unter „Kalender“ prüfen. Klappt ein Kalender nicht, steht dort eine gelbe Meldung mit dem Grund (die Adresse selbst zeigt Hearth nie an).

Hearth holt die Kalender beim Anschauen, höchstens alle 15 Minuten; „Aktualisieren“ holt sofort. Wird eine Adresse in Google zurückgesetzt, die neue in `hearth.env` eintragen und neu starten.

## 6. Betrieb

```bash
ssh pi
sudo -iu hearth                                   # alle Podman-/Dienst-Befehle als hearth
export XDG_RUNTIME_DIR=/run/user/$(id -u)         # nur nötig, falls systemctl --user meckert
systemctl --user status hearth                    # läuft er?
journalctl --user -u hearth -n 50                 # Meldungen
systemctl --user restart hearth                   # neu starten
podman stats --no-stream                          # Speicherverbrauch
```

| Was | Wo |
| --- | --- |
| Datenbank | `/opt/hearth/daten/hearth.db` (eine Datei, SQLite) |
| Sicherungen vor jedem Update | `/opt/hearth/sicherung/` (die letzten 10) |
| Konfiguration, iCal-Adressen | `/opt/hearth/hearth.env` (nur dort, nie ins Repo; siehe 5a) |
| Laufende Version | `/opt/hearth/app` → `/opt/hearth/releases/<version>` (die letzten 3 bleiben) |

**Zurück zur vorigen Version:** `ln -sfn /opt/hearth/releases/<alt> /opt/hearth/app` (als root), dann als `hearth` `bash /opt/hearth/app/deploy/pi/aktualisieren.sh`. Die Datenbank bleibt, neue Migrationen werden aber nicht zurückgedreht: im Zweifel die Sicherung aus `/opt/hearth/sicherung/` zurückkopieren (Dienst vorher stoppen).

## 7. Wenn etwas hakt

| Meldung | Abhilfe |
| --- | --- |
| `newuidmap: … not found` / `cannot set up namespace` | `apt install uidmap`, dann `grep hearth /etc/subuid` prüfen |
| `slirp4netns … not found` | `apt install slirp4netns` |
| `Failed to connect to bus` bei `systemctl --user` | `export XDG_RUNTIME_DIR=/run/user/$(id -u hearth)`; Linger prüfen: `loginctl show-user hearth -p Linger` |
| Hinweis „ohne Speichergrenze“ | harmlos. Der Pi-Kernel delegiert den Speicher-Controller nicht an Benutzer; Hearth braucht ca. 50–80 MB |
| Seite lädt nicht vom Handy | Läuft er (`curl localhost:8091/api/kern/status` auf dem Pi)? Gäste-WLAN statt Heim-WLAN? |
