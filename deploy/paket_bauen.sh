#!/usr/bin/env bash
# Baut auf dem PC (WSL/Ubuntu) ein fertiges Paket für den Pi: dist/hearth-<version>.tar.gz
# Enthält Backend, Module, das gebaute Frontend und die Deploy-Dateien. Auf dem Pi wird nur noch
# das Container-Image (Python-Pakete) gebaut, kein Node.
#
#   ./deploy/paket_bauen.sh            Frontend bauen, Tests, Paket
#   ./deploy/paket_bauen.sh --ohne-tests
set -euo pipefail
cd "$(dirname "$0")/.."

TESTS=1
for arg in "$@"; do
  case "$arg" in
    --ohne-tests) TESTS=0 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $arg" >&2; exit 1 ;;
  esac
done

VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' backend/hearth/__init__.py)
[ -n "$VERSION" ] || { echo "VERSION in backend/hearth/__init__.py nicht gefunden" >&2; exit 1; }

echo "→ Werkstatt (Submodul) prüfen"
git submodule update --init vendor/styleguides
WERKSTATT=$(git -C vendor/styleguides describe --tags --exact-match 2>/dev/null || echo "kein Tag")
[ "$WERKSTATT" = "werkstatt-v1.1.0" ] || echo "   Hinweis: Werkstatt steht auf '$WERKSTATT', erwartet werkstatt-v1.1.0"

echo "→ Frontend bauen"
(
  cd frontend
  if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
  npm run build
)
[ -f frontend/build/index.html ] || { echo "Frontend-Build fehlt (frontend/build/index.html)" >&2; exit 1; }

if [ "$TESTS" = 1 ]; then
  echo "→ Backend-Tests"
  PY=python3
  if [ -x backend/.venv/bin/python ]; then PY="$PWD/backend/.venv/bin/python"; fi
  (cd backend && "$PY" -m unittest discover -s tests -t .)
fi

echo "→ Paket schnüren"
mkdir -p dist
echo "$VERSION" > VERSION
tar --exclude='__pycache__' --exclude='*.pyc' --exclude='node_modules' --exclude='frontend/src' \
  -czf "dist/hearth-$VERSION.tar.gz" \
  VERSION .containerignore backend/hearth backend/requirements.txt modules frontend/build deploy
rm VERSION
echo "✓ dist/hearth-$VERSION.tar.gz ($(du -h "dist/hearth-$VERSION.tar.gz" | cut -f1))"
