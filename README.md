# CashFlet

**¿Cuánto te queda este mes?** App de Android para saberlo de un vistazo, y también cuánto puedes gastar al día.
Web: [kalexnolasco.github.io/cashflet](https://kalexnolasco.github.io/cashflet/) · Descarga:
[última versión](https://github.com/kalexnolasco/cashflet/releases/latest)

| Este mes | Apuntar | Metas |
|---|---|---|
| <img src="web/capturas/mes.png" width="220" alt="Lo que queda, con datos inventados"> | <img src="web/capturas/apuntar.png" width="220" alt="Apuntar un gasto"> | <img src="web/capturas/metas.png" width="220" alt="Metas de ahorro"> |

## Qué hace

- **Este mes**: lo que queda de verdad, con los gastos fijos que aún no han llegado y el ahorro ya descontados.
- **Apuntar en tres toques**: cantidad, categoría y listo.
- **Topes por categoría**: verde, amarillo cerca del tope, rojo si te pasas.
- **Fijos**: el sueldo, el alquiler o el seguro anual se apuntan solos el día que toca.
- **Me devuelven**: un Bizum o una devolución resta en su categoría.
- **Metas**: guardar un poco al mes para algo.
- **Cierre de mes**: una imagen para compartir, con cantidades o solo con porcentajes.
- **Tu mes empieza cuando cobras**, si quieres.
- **Copia de seguridad** en un archivo, y todos los apuntes en CSV.

En español y en inglés (*in Spanish and English*): se elige al empezar y se cambia en Ajustes.

No se conecta al banco, no pide cuenta y no tiene anuncios. El APK ni siquiera pide el permiso de internet: la app
no envía nada. Si tienes activada la copia de seguridad de Android, el móvil puede incluirla en tu cuenta de Google.

## Con un agente

Si te manejas con la consola, puedes compilar una versión personal que se conecta con tu ordenador. Así tu agente apunta
gastos, te hace informes y te avisa: [agente/README.md](agente/README.md). La app de descarga no lleva nada de eso.

## Instalar

Descarga el APK desde la web o desde las versiones, ábrelo y acepta instalarlo. Vale para móviles Android de 64 bits.
Las versiones nuevas se instalan encima sin perder nada.

## Desarrollo

Python con [Flet](https://flet.dev) 0.28.3 y SQLite.

```bash
uv sync                                  # dependencias
uv run python main.py                    # la app en el PC
uv run pytest -q && uv run ruff check .  # pruebas
uv run flet build apk --arch arm64-v8a   # el APK
python3 web/generar.py                   # la web, en web/publico
```

Cómo está hecho por dentro: [AGENTS.md](AGENTS.md). Cambios: [CHANGELOG.md](CHANGELOG.md).

## Licencia

[MIT](LICENSE). Las letras, Bricolage Grotesque y Martian Mono, son de sus autores, con licencia OFL
(en `assets/fonts`). CashFlet es una libreta para tus cuentas, no asesoramiento financiero.
