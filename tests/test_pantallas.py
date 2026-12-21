"""La app entera sobre un `ft.Page` auténtico, con un móvil de mentira al otro lado del cable.

Un `MagicMock` de página lo acepta todo; Flet, no: un control retirado se queda sin página y su `update()` falla.
"""

from __future__ import annotations

import asyncio
import io
import random
from datetime import date, timedelta
from types import SimpleNamespace

import flet as ft
import pytest
from flet.core.connection import Connection
from PIL import Image

import copia
import cuentas
import flet_reconnect
import imagen
import muestra
from datos import Datos
from main import App
from pantallas import comun
from theme import C

HOY = date(2026, 12, 21)


class Movil(Connection):
    """Contesta como el cliente de Flutter: un id por control nuevo."""

    def __init__(self):
        super().__init__()
        self.n = 0

    def _id(self, cmd) -> str:
        if cmd.attrs.get("id"):
            return cmd.attrs["id"]
        self.n += 1
        return f"_{self.n}"

    def send_commands(self, session_id, commands):
        lineas = [" ".join(self._id(x) for x in c.commands) for c in commands if c.name == "add"]
        return SimpleNamespace(results=lineas, error="")

    def send_command(self, session_id, command):
        return SimpleNamespace(result="", error="")


@pytest.fixture
def abrir(monkeypatch):
    # Una pantalla rota se ve como un aviso; en los tests tiene que fallar.
    def roto(que, detalle=""):
        raise AssertionError(f"{que}: {detalle}")

    monkeypatch.setattr(flet_reconnect, "record", roto)
    loops = []

    def _abrir(llena=True, hoy=HOY):
        loop = asyncio.new_event_loop()
        loops.append(loop)
        page = ft.Page(Movil(), "prueba", loop)
        monkeypatch.setattr(page, "run_task", lambda *a, **k: None)
        d = Datos(":memory:")
        if llena:
            muestra.llenar(d, hoy)
        reloj = [hoy]
        a = App(page, d, lambda: reloj[0])
        a.reloj = reloj
        page.add(a.zona, a.barra)
        a.refrescar()
        return a

    yield _abrir
    for x in loops:
        x.close()


def todos(c):
    """Un control y todo lo que lleva dentro."""
    if c is None:
        return
    yield c
    for hijo in c._get_children():
        yield from todos(hijo)


def textos(c) -> str:
    return "\n".join(str(x.value) for x in todos(c) if isinstance(x, ft.Text) and x.value).replace("\u00a0", " ")


def pantalla(app) -> str:
    return textos(app.zona)


def tocar(donde, t: str):
    """Toca lo más pequeño que se puede tocar y contiene ese texto (o tiene esa ayuda)."""
    raiz = donde.page.views[-1] if isinstance(donde, App) else donde
    if isinstance(donde, App):
        candidatos = [x for r in (donde.zona, donde.barra) for x in todos(r)]
    else:
        candidatos = list(todos(raiz))
    vale = [
        x
        for x in candidatos
        if isinstance(x, ft.Container) and x.on_click and (x.tooltip == t or t in textos(x).split("\n"))
    ]
    assert vale, f"no hay nada que tocar con «{t}»"
    min(vale, key=lambda x: sum(1 for _ in todos(x))).on_click(None)


def dialogo(app) -> ft.AlertDialog:
    abiertos = [c for c in app.page._Page__offstage.controls if isinstance(c, ft.AlertDialog) and c.open]
    assert abiertos, "no hay ningún diálogo abierto"
    return abiertos[-1]


def rellenar(donde, **valores):
    campos = {c.label: c for c in todos(donde) if isinstance(c, ft.TextField)}
    for clave, v in valores.items():
        nombre = next(n for n in campos if n.lower().startswith(clave.replace("_", " ")))
        campos[nombre].value = v


def test_todas_las_pantallas_se_pintan_llenas_y_vacias(abrir):
    for llena in (True, False):
        a = abrir(llena)
        for p in a.pantallas:
            a.ir(p)
            assert pantalla(a)
        for n in (-1, -1, 1):
            for p in ("mes", "gastos", "cierre"):
                a.ir(p)
                a.mover_mes(n)


def test_mes_dice_lo_que_queda(abrir):
    a = abrir()
    r = cuentas.resumir(a.datos, a.mes, HOY)
    t = pantalla(a)
    assert "Te queda" in t
    assert f"Puedes gastar {r.al_dia // 100} € al día hasta el 31 dic." in t
    assert "Luz" in t  # por llegar
    assert "6,00 € de más" in t  # comer fuera: 96 de 90


def test_apuntar_en_tres_toques(abrir):
    a = abrir()
    antes = len(a.datos.movimientos())
    tocar(a, "Apuntar un gasto")
    for tecla in "12,5":
        tocar(a, tecla)
    assert "12,5 €" in pantalla(a)
    tocar(a, "Compra")
    m = a.datos.movimientos()[0]
    assert (len(a.datos.movimientos()), m.cents, m.fecha) == (antes + 1, 1250, HOY)
    assert a.datos.categoria(m.categoria_id).nombre == "Compra"
    assert a.actual == "mes"


def test_sin_cantidad_no_se_apunta(abrir):
    a = abrir()
    antes = len(a.datos.movimientos())
    a.apuntar()
    tocar(a, "Compra")
    tocar(a, "0")
    tocar(a, "Compra")
    assert len(a.datos.movimientos()) == antes
    assert a.actual == "apuntar"


def test_la_cifra_sigue_viva_despues_de_repintar(abrir):
    a = abrir()
    a.apuntar()
    tocar(a, "5")
    a.refrescar()
    tocar(a, "0")
    cifra = a.pantallas["apuntar"]._cifra
    assert cifra.page is a.page
    assert cifra.value == "50 €"


def test_corregir_y_borrar(abrir):
    a = abrir()
    a.ir("gastos")
    tocar(a, "Pan y fruta")
    assert "8,60 €" in pantalla(a)
    tocar(a, "Borrar cifra")
    tocar(a, "5")
    tocar(a, "Ocio")
    tocar(a, "Guardar")
    m = next(m for m in a.datos.movimientos() if m.nota == "Pan y fruta")
    assert (m.cents, a.datos.categoria(m.categoria_id).nombre) == (865, "Ocio")
    assert a.actual == "gastos"
    tocar(a, "Pan y fruta")
    tocar(a, "Borrar")
    tocar(dialogo(a), "Borrar")
    assert not any(m.nota == "Pan y fruta" for m in a.datos.movimientos(a.mes))


def test_tocar_una_categoria_ensena_solo_sus_gastos(abrir):
    a = abrir()
    tocar(a, "Transporte")
    t = pantalla(a)
    assert a.actual == "gastos"
    assert "Taxi" in t and "Cumpleaños" not in t
    a.ir("mes")
    a.ir("gastos")
    assert "Cumpleaños" in pantalla(a)


def test_atras_vuelve_siempre_y_en_mes_sale(abrir):
    a = abrir()
    for desde, hasta in (("categorias", "ajustes"), ("fijos", "ajustes"), ("cierre", "mes"), ("metas", "mes")):
        a.ir(desde)
        assert a.page.views[-1].can_pop is False
        assert a.atras()
        assert a.actual == hasta
    a.ir("gastos")
    a.apuntar()
    a.atras()
    assert a.actual == "gastos"
    a.ir("mes")
    assert a.page.views[-1].can_pop is True
    assert not a.atras()


def test_la_primera_vez_de_principio_a_fin(abrir):
    a = abrir(llena=False)
    assert a.actual == "bienvenida"
    tocar(a, "Empezar")
    campos = [c for c in todos(a.zona) if isinstance(c, ft.TextField)]
    campos[0].value, campos[1].value = "1.620", "40"
    tocar(a, "Seguir")
    assert campos[1].error_text == "Del 1 al 31"
    campos[1].value = "30"
    tocar(a, "Seguir")
    topes = [c for c in todos(a.zona) if isinstance(c, ft.TextField)]
    topes[1].value = "300"
    tocar(a, "Gimnasio")  # marcar otra no borra lo escrito
    topes = [c for c in todos(a.zona) if isinstance(c, ft.TextField)]
    assert topes[1].value == "300"
    tocar(a, "Seguir")
    assert a.datos.inicio == 28
    assert a.pantallas["bienvenida"].paso == 3
    tocar(a, "Añadir un gasto fijo")
    d = dialogo(a)
    rellenar(d, nombre="Alquiler", cantidad="685")
    tocar(d, "Guardar")
    assert "Alquiler" in pantalla(a)
    tocar(a, "Listo")
    assert a.actual == "mes"
    r = cuentas.resumir(a.datos, a.mes, HOY)
    # El sueldo del 30 de noviembre ya está; el alquiler del día 1, también.
    assert (r.ingresos, r.gastos, r.queda) == (162000, 68500, 93500)


def test_metas(abrir):
    a = abrir()
    a.ir("metas")
    antes = cuentas.resumir(a.datos, a.mes, HOY).queda
    tocar(a, "Guardar 25 €")
    movil = next(m for m in a.datos.metas() if m.nombre == "Móvil nuevo")
    assert movil.guardado == 17500
    assert cuentas.resumir(a.datos, a.mes, HOY).queda == antes
    tocar(a, "Sacar dinero")
    d = dialogo(a)
    rellenar(d, cantidad="9999")
    tocar(d, "Sacar")
    assert d.open  # no hay tanto
    rellenar(d, cantidad="10")
    tocar(d, "Sacar")
    assert not d.open


def test_crear_una_categoria_mientras_apuntas(abrir):
    a = abrir()
    a.apuntar()
    tocar(a, "9")
    tocar(a, "Nueva")
    d = dialogo(a)
    rellenar(d, nombre="Mascota")
    tocar(d, "Guardar")
    m = a.datos.movimientos()[0]
    assert (m.cents, a.datos.categoria(m.categoria_id).nombre) == (900, "Mascota")


def test_cambia_el_dia_con_la_app_abierta(abrir):
    a = abrir()
    a.reloj[0] = date(2027, 1, 2)
    a.al_volver()
    assert a.mes.nombre == "enero"
    assert cuentas.resumir(a.datos, a.mes, a.hoy()).ingresos == 162000
    a.reloj[0] = date(2027, 2, 2)
    a.mover_mes(-1)
    a.al_volver()
    assert a.mes.nombre == "febrero"  # estabas mirando un mes viejo: vuelves al de ahora


def test_guardar_y_restaurar_desde_ajustes(abrir, tmp_path, monkeypatch):
    monkeypatch.setattr(comun, "carpetas", lambda: [tmp_path / "Download"])
    a = abrir()
    a.ir("ajustes")
    tocar(a, "Guardar copia")
    tocar(a, "Hoja de cálculo")
    archivo = next((tmp_path / "Download").glob("cashflet-copia-*.json"))
    assert list((tmp_path / "Download").glob("*.csv"))
    b = abrir(llena=False)
    b.pantallas["ajustes"]._elegido(SimpleNamespace(files=[SimpleNamespace(path=str(archivo))]))
    tocar(dialogo(b), "Restaurar")
    assert copia.hoja(b.datos) == copia.hoja(a.datos)
    assert b.actual == "mes"


# ── la imagen para compartir ──


@pytest.mark.parametrize("con", [True, False])
def test_la_imagen_del_cierre(abrir, tmp_path, monkeypatch, con):
    monkeypatch.setattr(comun, "carpetas", lambda: [tmp_path / "Download"])
    a = abrir()
    a.ir("cierre")
    tocar(a, "Con cantidades" if con else "Sin cantidades")
    tocar(a, "Guardar la imagen")
    (f,) = (tmp_path / "Download").glob("*.png")
    assert Image.open(f).size == (imagen.ANCHO, imagen.ALTO)
    assert ("sin-cantidades" in f.name) is not con


def test_sin_cantidades_no_se_escapa_ni_un_euro(abrir, monkeypatch):
    a = abrir()
    a.ir("cierre")
    tocar(a, "Sin cantidades")
    assert "€" not in pantalla(a)
    escrito = []
    from PIL import ImageDraw

    original = ImageDraw.ImageDraw.text
    monkeypatch.setattr(
        ImageDraw.ImageDraw, "text", lambda s, xy, t, *r, **k: (escrito.append(t), original(s, xy, t, *r, **k))[1]
    )
    imagen.cierre(cuentas.resumir(a.datos, a.mes, HOY), con_cantidades=False)
    assert escrito and not any("€" in t for t in escrito)


def test_la_imagen_aguanta_de_todo(abrir):
    a = abrir(llena=False)
    for n in range(15):
        c = a.datos.guardar_categoria(f"Categoría larguísima número {n}", "otros", 100, HOY)
        a.datos.apuntar("gasto", 99_999_999 if n == 0 else 1, HOY, categoria_id=c)
    r = cuentas.resumir(a.datos, a.mes, HOY)
    for con in (True, False):
        assert Image.open(io.BytesIO(imagen.cierre(r, con_cantidades=con))).size[0] == imagen.ANCHO


# ── que se lea ──


def _luz(color: str) -> float:
    v = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


@pytest.mark.parametrize(
    ("letra", "fondo"),
    [
        (C.tinta, C.hoja), (C.tinta2, C.hoja), (C.gris, C.hoja), (C.gris, C.blanco), (C.verde, C.blanco),
        (C.verde, C.verde_suave), (C.verde, C.hoja), (C.blanco, C.verde), (C.blanco, C.rojo), (C.rojo, C.rojo_suave),
        (C.rojo, C.blanco), (C.tinta, C.amarillo), (C.tinta2, C.verde_suave), (C.tinta2, C.rojo_suave),
        (C.amarillo, C.tinta), (C.amarillo, C.verde),
    ],
)  # fmt: skip
def test_el_contraste_se_lee(letra, fondo):
    a, b = sorted((_luz(letra), _luz(fondo)), reverse=True)
    minimo = 3.0 if letra == C.amarillo else 4.5  # el amarillo solo va en letra grande
    assert (a + 0.05) / (b + 0.05) >= minimo


# ── al azar: tocar sin parar ──


@pytest.mark.parametrize("semilla", range(8))
def test_tocar_a_lo_loco_no_rompe_nada(abrir, monkeypatch, tmp_path, semilla):
    monkeypatch.setattr(comun, "carpetas", lambda: [tmp_path / "Download"])
    azar = random.Random(semilla)
    a = abrir(llena=semilla % 2 == 0)
    monkeypatch.setattr(a.page, "launch_url", lambda *x, **k: None)
    monkeypatch.setattr(ft.FilePicker, "pick_files", lambda *x, **k: None)
    for _ in range(250):
        if azar.random() < 0.02:
            a.reloj[0] += timedelta(days=azar.choice([1, 9, 40]))
            a.al_volver()
        if azar.random() < 0.05:
            a.atras()
            continue
        abiertos = [c for c in a.page._Page__offstage.controls if isinstance(c, ft.AlertDialog) and c.open]
        raices = abiertos[-1:] or [a.zona, a.barra]
        for r in raices:
            for c in todos(r):
                if isinstance(c, ft.TextField) and azar.random() < 0.7:
                    c.value = azar.choice(["12", "3,50", "", "x", "28", "Algo", "1.200"])
        cosas = [c for r in raices for c in todos(r) if isinstance(c, ft.Container) and c.on_click]
        azar.choice(cosas).on_click(None)
        assert "Algo ha fallado" not in pantalla(a)
        r = cuentas.resumir(a.datos, a.mes, a.hoy())
        assert sum(x.gastado for x in r.lineas) == r.gastos
