# CashFlet por dentro

| Fichero | Qué es |
|---|---|
| `dinero.py` | Leer y escribir euros, y el teclado de «Apuntar» |
| `idioma.py` | Español e inglés: `di("texto en español")` y su traducción en `EN` |
| `meses.py` | El mes de cada uno, que puede empezar del 1 al 28 |
| `datos.py` | SQLite: categorías, topes, fijos, metas y movimientos |
| `cuentas.py` | Lo que queda, por día y por categoría |
| `turno.py` | Los toques, de uno en uno (Flet los reparte en hilos) |
| `copia.py` | Copia JSON y hoja CSV |
| `bote.py`, `imagen.py` | El bote en SVG (app y web) y en PNG (imagen del cierre e icono). Si cambia uno, cambia el otro |
| `theme.py`, `iconos.py`, `pantallas/` | Lo que se ve |
| `ordenes.py`, `sincro.py`, `agente/` | La versión personal conectada a un agente ([diseño](docs/superpowers/specs/2026-12-21-agente-design.md)). Fuera del APK público |
| `muestra.py` | Datos inventados para pruebas y capturas |
| `web/generar.py` | La web, con rutas relativas |

## Reglas

- El dinero son **céntimos enteros**. Nunca `float`.
- «Te queda» = lo que entra − gastado − ahorrado − fijos por llegar − ahorro por apartar. Cobrar o pagar un fijo, o guardar
  lo previsto en una meta, no lo cambia: hay pruebas de ello.
- Un fijo se apunta **una vez por mes**. `aplicados` lo recuerda aunque el apunte se borre o cambie el día.
- Un gasto en negativo es una devolución; en una meta, dinero que sale.
- Cambiar un tope vale desde este mes; los anteriores conservan el suyo.
- Todo lo que escribe va dentro de `datos.escribir()`: o entra entero o no entra.
- Los controles se crean en `build()`. Flet deja sin página a los que se retiran y su `update()` falla en silencio.
- **Sin red**: el APK público no pide `INTERNET`. Solo `sincro.py` la usa, y `app.exclude` lo deja fuera; nada más puede
  importarlo (hay una prueba). La versión personal sale de `agente/compilar.sh` y no se publica.
- El móvil manda: el agente deja encargos y el móvil los aplica una sola vez, en la fila de los toques.
- El id de Android es `com.kalexnolasco.cashflet` y no se cambia: con otro id, la app se instalaría al lado, vacía.
- Un solo tema, claro. Los colores salen de `theme.C`, con el contraste comprobado en las pruebas.
- Textos en español sencillo, con frases cortas, siempre dentro de `di()` y con su inglés en `idioma.EN`: una prueba falla
  si falta alguno. Lo que escribe cada uno no se traduce. `sincro.py` y `agente/` van solo en español.

## Publicar

1. `VERSION`, `pyproject.toml` (y sube `build_number`) y `VERSION` de `pantallas/ajustes.py` iguales (hay una prueba), y su entrada en `CHANGELOG.md`.
2. `pytest`, `ruff check .`, `ruff format --check .`.
3. APK `x86_64`, probado en el emulador con `scripts/emulador/`; después, `rm -rf build` y APK `arm64-v8a`.
4. Comprueba que el APK no lleva `INTERNET` (`aapt2 dump permissions`).
5. `gh release create vX.Y.Z CashFlet-X.Y.Z-arm64.apk`. El nombre importa: el botón de la web apunta a él.
