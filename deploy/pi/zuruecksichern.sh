#!/usr/bin/env bash
# Spielt eine Sicherung zurück. Läuft als Benutzer hearth auf dem Pi:
#
#   sudo -iu hearth bash /opt/hearth/app/deploy/pi/zuruecksichern.sh                  zeigt die Sicherungen
#   sudo -iu hearth bash /opt/hearth/app/deploy/pi/zuruecksichern.sh hearth-2026-12-03.db.gz
#
# Nimmt nächtliche Sicherungen (hearth-JJJJ-MM-TT.db.gz) und die Kopien vor einem Update
# (hearth.db.<zeit>.vor-<version>) aus /opt/hearth/sicherung, oder einen vollen Pfad, z. B. eine vom PC
# zurückkopierte Datei. Der aktuelle Stand wird vorher als hearth.db.<zeit>.vor-zuruecksichern gesichert.
set -euo pipefail

DATEN=/opt/hearth/daten
SICHERUNG=/opt/hearth/sicherung
PORT="${HEARTH_PORT:-8091}"
DIENST=hearth.service

[ "$(id -un)" = hearth ] || { echo "Bitte als Benutzer hearth ausführen (sudo -iu hearth …)." >&2; exit 1; }
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"

if [ $# -ne 1 ]; then
  echo "Vorhandene Sicherungen (neueste zuerst):"
  ls -1t "$SICHERUNG" 2>/dev/null | grep -E '^hearth(-[0-9-]+\.db\.gz|\.db\.)' | head -n 30 || true
  echo
  echo "Aufruf: $0 <name oder pfad>"
  exit 1
fi

QUELLE="$1"
[ -f "$QUELLE" ] || QUELLE="$SICHERUNG/$1"
[ -f "$QUELLE" ] || { echo "Nicht gefunden: $1" >&2; exit 1; }

NEU="$DATEN/hearth.db.zurueck"
rm -f "$NEU"
case "$QUELLE" in
  *.gz) gzip -dc "$QUELLE" > "$NEU" ;;
  *) cp "$QUELLE" "$NEU" ;;
esac
if [ "$(head -c 15 "$NEU")" != "SQLite format 3" ]; then
  rm -f "$NEU"
  echo "Das ist keine SQLite-Datenbank: $QUELLE" >&2
  exit 1
fi
# Kopie vor einem Update: zugehörige WAL-Datei mitnehmen, sonst fehlen die letzten Änderungen
WAL_QUELLE="$(dirname "$QUELLE")/$(basename "$QUELLE" | sed 's/^hearth\.db\./hearth.db-wal./')"
[ "$WAL_QUELLE" != "$QUELLE" ] && [ -f "$WAL_QUELLE" ] || WAL_QUELLE=""

echo "→ Dienst anhalten"
systemctl --user stop "$DIENST"

echo "→ Aktuellen Stand sichern"
ZEIT=$(date +%Y-%m-%d_%H%M)
for f in "$DATEN"/hearth.db "$DATEN"/hearth.db-wal; do
  if [ -f "$f" ]; then cp -p "$f" "$SICHERUNG/$(basename "$f").$ZEIT.vor-zuruecksichern"; fi
done

echo "→ $(basename "$QUELLE") einspielen"
rm -f "$DATEN/hearth.db-wal" "$DATEN/hearth.db-shm"
mv -f "$NEU" "$DATEN/hearth.db"
if [ -n "$WAL_QUELLE" ]; then cp "$WAL_QUELLE" "$DATEN/hearth.db-wal"; fi

echo "→ Dienst starten"
systemctl --user start "$DIENST"
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$PORT/api/kern/status" >/dev/null 2>&1; then
    echo "✓ Zurückgesichert, Hearth antwortet (nach ${i}s). Vorheriger Stand: $SICHERUNG/hearth.db.$ZEIT.vor-zuruecksichern"
    exit 0
  fi
  sleep 1
done
echo "✗ Hearth antwortet nicht. Letzte Meldungen:" >&2
journalctl --user -u "$DIENST" -n 30 --no-pager >&2 || true
exit 1
