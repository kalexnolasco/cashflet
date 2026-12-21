# CashFlet con un agente

## Para qué
Decirle a un agente «apunta 12 € en comer fuera» o «¿cómo voy?», pedirle informes y recibir avisos por Telegram.

## Lo que no puede pasar
- Que la app pública use internet. La conexión va solo en una versión personal, que se compila aparte.
- Que un apunte entre dos veces, o que el agente corrija uno distinto del que vio.
- Que las cuentas pasen por un servidor de terceros. Dos excepciones que elige cada uno: el modelo del agente ve lo que
  el agente consulte, y Telegram, el texto de los avisos.

## Caminos
| | Automático (elegido) | Con enlaces | Servidor en la nube |
|---|---|---|---|
| Cómo | Servicio en el PC, por Tailscale | El agente manda un enlace que abre la app | La app sincroniza con un servidor |
| A favor | Informes y avisos con datos al día | Sin internet | El PC puede estar apagado |
| En contra | PC encendido y Tailscale en el móvil | Hay que confirmar cada apunte; sin informes | Las cuentas salen de casa |

## Cómo funciona
- **El móvil manda.** El PC guarda la última copia que le mandó y una bandeja de encargos. No hay dos bases que mezclar.
- Al abrir la app, al volver a ella y después de cada cambio: el móvil manda su copia y recoge los encargos; los aplica y
  manda la copia nueva. Cada encargo lleva un id y el móvil recuerda los que ya hizo.
- Corregir y borrar llevan cómo era el apunte. Si en el móvil ya no es así, se rechaza y el agente se entera.
- El agente ve la copia con los encargos pendientes ya puestos.
- Se empareja con un código de 8 cifras, de un solo uso y 10 minutos. Vale un móvil a la vez.
- El servicio escucha solo en 127.0.0.1 y en la dirección de Tailscale. Móvil y agente tienen claves distintas.
- API HTTP con JSON, para cualquier agente (Claude, uno con OpenRouter…); encima, una orden de consola y una skill.
- Lo del agente sale marcado «Agente» y se puede deshacer. Para borrar, la skill manda preguntar antes, y la API exige
  `confirmado`.
- Avisos, de 9 a 22 h y una vez cada uno: categoría cerca del tope o pasada, fijo que llega mañana, resumen los lunes y
  cierre de mes. Todo lo que toque a la vez va en un solo mensaje.

## Queda fuera
Que el agente cambie topes, fijos, categorías o metas. Y un chat propio: cada uno usa su agente.

## Ficheros
`ordenes.py` (aplicar encargos; lo usan móvil y PC), `sincro.py` (el lado del móvil), `agente/` (servicio, consola,
avisos, skill, instalación y compilación personal). El APK público no lleva ninguno.
