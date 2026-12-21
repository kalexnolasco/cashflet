"""Genera la web (cash.kalexnolasco.com) en `web/publico/`. Sin dependencias: solo la librería estándar.

Todas las rutas son relativas: funciona igual en el dominio propio y en kalexnolasco.github.io/cashflet.
"""

from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
RAIZ = WEB.parent
sys.path.insert(0, str(RAIZ))

from bote import bote  # noqa: E402

DOMINIO = "cash.kalexnolasco.com"
REPO = "https://github.com/kalexnolasco/cashflet"
VERSION = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
APK = f"{REPO}/releases/download/v{VERSION}/CashFlet-{VERSION}-arm64.apk"
FUENTES = ("Bricolage-500.ttf", "Bricolage-800.ttf", "MartianMono-400.ttf", "MartianMono-700.ttf")
DESCRIPCION = (
    "Cuánto puedes gastar al día, de un vistazo. App de Android gratis, sin cuenta, sin anuncios y sin internet."
)

e = html.escape

CAPTURAS = (
    (
        "mes",
        "Lo que queda de verdad",
        "Ya están descontados el alquiler, la luz que aún no ha llegado y lo que quieres ahorrar.",
    ),
    ("apuntar", "Tres toques", "Cantidad, categoría y listo. Si te equivocas, «Deshacer»."),
    ("topes", "Verde, amarillo, rojo", "Cada categoría con su tope: bien, cerca o pasado."),
    ("metas", "Para algo", "50 € al mes para las vacaciones. Se apartan solos de lo que puedes gastar."),
    ("cierre", "Cierre de mes", "En qué se ha ido y si gastaste más o menos que el mes anterior."),
)
RESPUESTAS = (
    ("¿Se conecta a mi banco?", "No. Los gastos los apuntas tú. Así no hay que dar ninguna clave a nadie."),
    (
        "¿Dónde están mis datos?",
        "En tu móvil. La app no tiene permiso para usar internet, así que no puede mandar nada. Si tienes activada la copia de seguridad de Android, el propio móvil puede incluir la app en tu cuenta de Google.",
    ),
    (
        "¿Y si cambio de móvil?",
        "En Ajustes, «Guardar copia» deja un archivo en Descargas. En el móvil nuevo, «Ya tengo una copia», en la primera pantalla.",
    ),
    (
        "¿Y si me hacen un Bizum?",
        "Con «Me devuelven», lo que te pagan resta del gasto: si pusiste tú la cena de todos, solo cuenta tu parte.",
    ),
    (
        "¿Y lo que se paga una vez al año?",
        "El seguro, el agua cada dos meses o una paga extra se ponen como fijos y salen solo cuando toca.",
    ),
    ("Cobro el día 28", "Pon que tu mes empieza el 28 y todo irá de nómina a nómina."),
    (
        "¿Está en Google Play?",
        "No. Se descarga desde aquí y Android te pedirá permiso para instalarla. Funciona en Android 7 o más nuevo, en móviles de 64 bits.",
    ),
    ("¿Hay versión para iPhone?", "De momento, no."),
    (
        "¿Puede usarla mi agente de IA?",
        "La app que se descarga, no: no usa internet. Si te manejas con la consola, en GitHub está cómo compilar tu propia versión, que se conecta solo con tu ordenador. La guía para el agente está en llms.txt.",
    ),
)


def captura(nombre: str, titulo: str, pie: str) -> str:
    return (
        f'<figure><img src="capturas/{nombre}.png" width="540" height="1200" alt="{e(titulo)}" loading="lazy">'
        f"<figcaption><b>{e(titulo)}</b>{e(pie)}</figcaption></figure>"
    )


def pagina() -> str:
    botes = {k: bote(n, k) for k, n in (("bien", 0.62), ("cerca", 0.2), ("pasado", 0.0))}
    # Las tres caras, para que la calculadora las cambie sin volver a escribir el dibujo.
    caras = json.dumps({k: v.split('stroke="none"/>\n')[-1].split("\n")[0] for k, v in botes.items()})
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CashFlet: cuánto puedes gastar al día</title>
<meta name="description" content="{e(DESCRIPCION)}">
<link rel="canonical" href="https://{DOMINIO}/">
<meta property="og:title" content="CashFlet: cuánto puedes gastar al día">
<meta property="og:description" content="{e(DESCRIPCION)}">
<meta property="og:image" content="https://{DOMINIO}/icon.png">
<meta property="og:locale" content="es_ES">
<meta name="theme-color" content="#0b7a3e">
<link rel="icon" href="icon.png">
<link rel="alternate" type="text/plain" href="llms.txt" title="Guía para agentes">
<link rel="stylesheet" href="estilo.css">
</head>
<body>
<header class="barra">
  <a class="marca" href="./"><img src="icon.png" alt="" width="34" height="34"><span>CashFlet</span></a>
  <nav><a href="#prueba">Pruébalo</a><a href="#app">La app</a><a href="#dudas">Dudas</a></nav>
</header>
<main>
<section class="portada">
  <div class="dentro">
    <div>
      <h1>¿Cuánto te queda este mes?</h1>
      <p class="entrada">CashFlet te lo dice de un vistazo, y también cuánto puedes gastar al día. Apuntas un gasto en tres toques y el bote baja.</p>
      <p class="acciones"><a class="boton" href="{APK}">Descargar para Android</a></p>
      <p class="letra">Versión {e(VERSION)}. Gratis, sin cuenta, sin anuncios y sin internet.</p>
    </div>
    <div class="bote">{botes["bien"]}</div>
  </div>
</section>

<section id="prueba" class="dentro prueba">
  <div>
    <h2>Pruébalo con tus números</h2>
    <p>Es la misma cuenta que hace la app. Nada de lo que muevas sale de esta página.</p>
    <form id="cuenta">
      <label>Entra al mes <output for="entra"></output><input type="range" id="entra" min="600" max="4000" step="20" value="1620"></label>
      <label>Gastos fijos <output for="fijos"></output><input type="range" id="fijos" min="0" max="2500" step="10" value="760"></label>
      <label>Quieres guardar <output for="guardar"></output><input type="range" id="guardar" min="0" max="1000" step="10" value="50"></label>
      <label>Llevas gastado <output for="gastado"></output><input type="range" id="gastado" min="0" max="2500" step="10" value="310"></label>
      <label>Días que quedan <output for="dias"></output><input type="range" id="dias" min="1" max="31" step="1" value="14"></label>
    </form>
  </div>
  <div class="resultado" id="resultado" aria-live="polite">
    <div class="bote" id="bote">{botes["bien"]}</div>
    <p><span id="etiqueta">Te quedan</span> <strong id="queda">500 €</strong></p>
    <p class="aldia" id="aldia">Puedes gastar 35 € al día.</p>
  </div>
</section>

<section id="app" class="app">
  <div class="dentro">
    <h2>Así es por dentro</h2>
    <p>Las cantidades de las capturas son inventadas.</p>
  </div>
  <div class="capturas" tabindex="0" aria-label="Capturas de la app">{"".join(captura(*c) for c in CAPTURAS)}</div>
</section>

<section class="dentro compartir">
  <div>
    <h2>Enseña el mes sin enseñar tu dinero</h2>
    <p>Al cerrar el mes, la app guarda una imagen lista para mandar. Con cantidades, para ti. Sin cantidades, solo con porcentajes, para los demás.</p>
  </div>
  <div class="par">
    <img src="capturas/imagen-con.png" width="540" height="675" alt="Resumen de diciembre con cantidades inventadas" loading="lazy">
    <img src="capturas/imagen-sin.png" width="540" height="675" alt="El mismo resumen, solo con porcentajes" loading="lazy">
  </div>
</section>

<section id="dudas" class="dentro dudas">
  <h2>Dudas</h2>
  <dl>{"".join(f"<div><dt>{e(p)}</dt><dd>{e(r)}</dd></div>" for p, r in RESPUESTAS)}</dl>
</section>

<section class="final"><div class="dentro">
  <h2>Empieza por lo que te queda hoy</h2>
  <p>Dos minutos: cuánto entra, qué se paga cada mes y a gastar sabiendo.</p>
  <p><a class="boton claro" href="{APK}">Descargar para Android</a></p>
</div></section>
</main>
<footer><div class="dentro">
  <p>CashFlet {e(VERSION)} · código abierto (MIT): <a href="{REPO}">GitHub</a> · también hago <a href="https://gym.kalexnolasco.com">IronFlet</a>, para el gimnasio.</p>
  <p>Es una libreta para tus cuentas, no asesoramiento financiero.</p>
</div></footer>
<script>
const CARAS = {caras.replace("<", chr(92) + "u003c")};
const COLOR = {{bien: "#3DBE74", cerca: "#F7C948", pasado: "#E5674F"}};
const $ = (id) => document.getElementById(id);
const IDS = ["entra", "fijos", "guardar", "gastado", "dias"];
const euros = (n) => (n < 0 ? "−" : "") + String(Math.abs(n)).replace(/\\B(?=(\\d{{3}})+$)/g, ".") + "\\u00a0€";
const dibujo = $("bote").querySelector("svg");
dibujo.querySelector("clipPath").id = "dentro2";
const capa = dibujo.querySelector("[clip-path]");
capa.setAttribute("clip-path", "url(#dentro2)");
const liquido = capa.querySelector("rect"), raya = [...capa.querySelectorAll("path")].at(-1);
const monedas = [...capa.children].filter((x) => x !== liquido && x !== raya);
const cara = dibujo.querySelector("g").lastElementChild;
function pintar() {{
  const v = Object.fromEntries(IDS.map((k) => [k, +$(k).value]));
  for (const k of IDS) document.querySelector(`output[for=${{k}}]`).textContent = k === "dias" ? v[k] : euros(v[k]);
  const queda = v.entra - v.fijos - v.guardar - v.gastado;
  const lleno = Math.max(0, Math.min(1, queda / v.entra));
  const estado = queda < 0 ? "pasado" : lleno < 0.1 && v.dias > 6 ? "cerca" : "bien";
  const y = 128 - 90 * (lleno ? 0.06 + 0.88 * lleno : 0);
  liquido.setAttribute("y", y); liquido.setAttribute("height", 140 - y); liquido.setAttribute("fill", COLOR[estado]);
  raya.setAttribute("d", `M10 ${{y}}h100`);
  const dy = y - {128 - 90 * (0.06 + 0.88 * 0.62):.1f};
  for (const m of monedas) {{ m.setAttribute("transform", `translate(0 ${{dy}})`); m.style.display = y <= 79 ? "" : "none"; }}
  cara.setAttribute("d", CARAS[estado].match(/ d="([^"]+)"/)[1]);
  $("resultado").dataset.estado = estado;
  $("etiqueta").textContent = queda < 0 ? "Te has pasado" : "Te quedan";
  $("queda").textContent = euros(Math.abs(queda));
  const d = Math.floor(Math.max(0, queda) / v.dias);
  $("aldia").textContent = queda < 0 ? "Toca frenar hasta fin de mes." : d < 1 ? "Menos de 1 € al día." : `Puedes gastar ${{euros(d)}} al día.`;
}}
$("cuenta").addEventListener("input", pintar);
$("cuenta").addEventListener("submit", (ev) => ev.preventDefault());
pintar();
</script>
</body>
</html>
"""


def generar(destino: Path) -> None:
    shutil.rmtree(destino, ignore_errors=True)
    (destino / "fuentes").mkdir(parents=True)
    (destino / "index.html").write_text(pagina(), encoding="utf-8")
    shutil.copy(WEB / "estilo.css", destino)
    shutil.copy(RAIZ / "agente" / "llms.txt", destino)
    shutil.copy(RAIZ / "assets" / "icon.png", destino)
    shutil.copytree(WEB / "capturas", destino / "capturas")
    for f in FUENTES:
        shutil.copy(RAIZ / "assets" / "fonts" / f, destino / "fuentes")
    (destino / "CNAME").write_text(DOMINIO + "\n", encoding="utf-8")
    (destino / ".nojekyll").touch()


if __name__ == "__main__":
    generar(WEB / "publico")
    print(WEB / "publico")
