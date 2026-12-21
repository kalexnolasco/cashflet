# CashFlet con tu agente

Dile a tu agente «apunta 12 € en comer fuera» o «¿cómo voy?». Hace falta un ordenador encendido y
[Tailscale](https://tailscale.com) en él y en el móvil. Es para quien se maneja con la consola.

```bash
agente/instalar.sh     # el servicio, la orden «cashflet» y la skill para Claude Code
agente/compilar.sh     # tu versión de la app, con permiso de internet; se instala encima de la pública
cashflet conectar      # dirección y código para poner en la app: Ajustes, «Mi agente»
```

- **Claude Code** usa la skill de [`skill/cashflet`](skill/cashflet/SKILL.md).
- **Cualquier otro agente**, con el modelo que sea: dale [`llms.txt`](llms.txt). Es una API HTTP con JSON.
- **Avisos** (cerca de un tope, fijo de mañana, resumen de los lunes y cierre de mes): en
  `~/.local/share/cashflet-agente/config.json`, `{"avisar": ["programa", "argumento"]}`. Recibe el texto por la entrada.

## Dónde van tus datos

Del móvil a tu ordenador, por tu red privada, y a ningún sitio más. El servicio escucha solo en `127.0.0.1` y en la
dirección de Tailscale. Dos cosas salen si tú quieres: lo que consulte tu agente lo ve el modelo que uses, y los avisos
pasan por el programa que elijas. Guarda las copias de los últimos 60 días con cambios.

Cómo está pensado: [diseño](../docs/superpowers/specs/2026-12-21-agente-design.md).
