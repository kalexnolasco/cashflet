#!/usr/bin/env bash
# Tu versión personal, con conexión: agente/compilar.sh [arm64-v8a|x86_64]
# Compila en una copia aparte, para que el permiso de internet no acabe nunca en la versión pública.
# Se instala encima de la pública (mismo id y misma firma) y conserva los datos. No la publiques.
set -euo pipefail
ARCH="${1:-arm64-v8a}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
FLET="${FLET:-flet}"  # puede llevar argumentos: FLET="python .venv/bin/flet"
OBRA="${OBRA:-$HOME/.cache/cashflet-personal}"
mkdir -p "$OBRA" "$RAIZ/dist"
rsync -a --delete --exclude .git --exclude build --exclude dist --exclude .venv --exclude '*.db' "$RAIZ/" "$OBRA/"
cd "$OBRA"
rm -rf build
sed -i 's/^"android.permission.INTERNET" = false$/"android.permission.INTERNET" = true/; s/"agente", "sincro.py", "ordenes.py",/"agente",/' pyproject.toml
grep -q '^"android.permission.INTERNET" = true$' pyproject.toml
if grep -q '"sincro.py"' pyproject.toml; then echo "sincro.py sigue fuera" >&2; exit 1; fi
$FLET build apk --arch "$ARCH" < /dev/null
SAL="$RAIZ/dist/CashFlet-personal-$(cat VERSION)-$ARCH.apk"
cp build/apk/app-release.apk "$SAL"
echo "$SAL"
