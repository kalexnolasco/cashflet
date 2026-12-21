#!/usr/bin/env bash
# Deja el servicio en marcha para tu usuario, la orden `cashflet` y la skill. Sin sudo. Se puede repetir.
#   agente/instalar.sh
# Avisos: pon en ~/.local/share/cashflet-agente/config.json {"avisar": ["programa", "…"]}; recibe el texto por la entrada.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
UNIDAD="$HOME/.config/systemd/user/cashflet-agente.service"
mkdir -p "$HOME/.local/bin" "$(dirname "$UNIDAD")"
ln -sfn "$AQUI/cashflet" "$HOME/.local/bin/cashflet"
if [ -d "$HOME/.claude/skills" ]; then ln -sfn "$AQUI/skill/cashflet" "$HOME/.claude/skills/cashflet"; fi
cat > "$UNIDAD" <<FIN
[Unit]
Description=CashFlet: conexión del móvil con tu agente

[Service]
ExecStart=/usr/bin/python3 "$AQUI/servidor.py"
Restart=always
RestartSec=10
UMask=0077
NoNewPrivileges=yes

[Install]
WantedBy=default.target
FIN
systemctl --user daemon-reload
systemctl --user enable cashflet-agente.service
systemctl --user restart cashflet-agente.service
echo "En marcha. Para conectar el móvil: cashflet conectar"
