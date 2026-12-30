"""La app en inglés: no falta ni sobra ningún texto, y lo de cada uno no se toca."""

from __future__ import annotations

import ast
import re
from datetime import date
from pathlib import Path

import pytest

import copia
import cuentas
import idioma
import imagen
from iconos import ICONOS, SUGERIDAS
from idioma import EN, di
from main import PESTANAS
from meses import larga, mes_de
from pantallas.apuntar import TIPOS
from pantallas.fijos import CADA
from tests.test_pantallas import HOY, abrir, dialogo, pantalla, textos, tocar, todos  # noqa: F401

RAIZ = Path(__file__).parent.parent
FICHEROS = [*RAIZ.glob("*.py"), *(RAIZ / "pantallas").glob("*.py")]
FUERA = {"idioma.py", "sincro.py", "ordenes.py", "muestra.py"}


def _dichos() -> set[str]:
    """Todo lo que pasa por `di()`, también las dos ramas de un `a if x else b`."""
    out = {n for _, n in (*TIPOS, *CADA)} | {n[1] for n in PESTANAS} | {n for n, *_ in SUGERIDAS}
    out |= {n for _, _, n in ICONOS.values()} | {"Ahorro"}  # la hoja de cálculo: m.tipo.capitalize()
    for f in FICHEROS:
        if f.name in FUERA:
            continue
        for n in ast.walk(ast.parse(f.read_text())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "di":
                a = n.args[0]
                ramas = [a.body, a.orelse] if isinstance(a, ast.IfExp) else [a]
                out |= {x.value for x in ramas if isinstance(x, ast.Constant)}
    return out


def test_no_falta_ni_sobra_ninguna_traduccion():
    assert _dichos() == set(EN)


def test_los_huecos_son_los_mismos():
    for es, en in EN.items():
        assert set(re.findall(r"{\w+}", es)) == set(re.findall(r"{\w+}", en)), es


def test_no_hay_textos_sin_pasar_por_el_traductor():
    """Un texto con tildes, eñes o signos en español, o varias palabras, tiene que ir dentro de `di()`."""
    sueltos = []
    for f in FICHEROS:
        if f.name in FUERA | {"flet_reconnect.py", "ajustes.py", "meses.py"}:
            continue
        arbol = ast.parse(f.read_text())
        docs = {id(n.value) for n in ast.walk(arbol) if isinstance(n, ast.Expr)}
        dentro = {
            id(x)
            for n in ast.walk(arbol)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("di", "ValueError", "AssertionError")
            for x in ast.walk(n)
        }
        modulo = {id(x) for n in arbol.body if isinstance(n, (ast.Assign, ast.AnnAssign)) for x in ast.walk(n)}
        for n in ast.walk(arbol):
            suelto = isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs | dentro | modulo
            if suelto and re.search(r"[áéíóúñ¿¡]", n.value.lower()):
                sueltos.append((f.name, n.value))
    assert not sueltos


def test_fechas_en_ingles():
    idioma.poner("en")
    assert larga(HOY, HOY) == "Today"
    assert larga(date(2026, 12, 14), HOY) == "Monday 14 December"
    assert larga(date(2025, 12, 15), HOY) == "Monday 15 December 2025"
    assert mes_de(date(2027, 1, 5), 28).rango == "28 Dec – 27 Jan"
    assert mes_de(date(2027, 1, 5), 28).nombre == "January"


@pytest.mark.parametrize("llena", [True, False])
def test_ninguna_pantalla_mezcla_idiomas(abrir, llena):  # noqa: F811
    a = abrir(llena)
    suyos = {c.nombre for c in a.datos.categorias(archivadas=True)} | {f.nombre for f in a.datos.fijos()}
    a.poner_idioma("en")
    espanol = {k for k, v in EN.items() if k != v and "{" not in k} - suyos
    for que in ("mes", "gastos", "metas", "ajustes", "categorias", "fijos", "cierre", "apuntar", "bienvenida"):
        for paso in range(4) if que == "bienvenida" else (0,):
            a.pantallas["bienvenida"].paso = paso
            a.ir(que)
            for linea in pantalla(a).split("\n") + textos(a.barra).split("\n"):
                assert linea not in espanol, (que, linea)
                assert not re.search(r"\b(el|del|Quedan|hasta|Faltan|Día|enero|diciembre)\b", linea), (que, linea)
            ayudas = {x.tooltip for x in todos(a.zona) if getattr(x, "tooltip", None)}
            assert not ayudas & espanol, que


def test_se_cambia_en_ajustes_y_se_recuerda(abrir):  # noqa: F811
    a = abrir()
    a.ir("ajustes")
    tocar(a, "Idioma · Language")
    tocar(dialogo(a), "English")
    tocar(dialogo(a), "Guardar")
    assert "Your data" in pantalla(a) and a.datos.ajuste("idioma") == "en"
    a.ir("mes")
    assert "You have left" in pantalla(a) and "Compra" in pantalla(a)  # sus categorías, como las escribió
    idioma.poner("es")
    a.poner_idioma()  # lo que hace al arrancar
    assert idioma.actual() == "en"


def test_empezar_en_ingles_crea_las_categorias_en_ingles(abrir):  # noqa: F811
    a = abrir(False)
    tocar(a, "English")
    tocar(a, "Start")
    tocar(a, "My income changes every month")
    tocar(a, "Next")
    assert "Groceries" in [c.nombre for c in a.datos.categorias()]
    assert "Compra" not in [c.nombre for c in a.datos.categorias()]


@pytest.mark.parametrize(("en_la_copia", "queda"), [(None, "en"), ("es", "es")])
def test_restaurar_una_copia(abrir, tmp_path, en_la_copia, queda):  # noqa: F811
    from types import SimpleNamespace

    vieja = abrir()
    if en_la_copia:
        vieja.datos.ajustar("idioma", en_la_copia)
    f = tmp_path / "c.json"
    f.write_bytes(copia.exportar(vieja.datos))
    a = abrir(False)
    a.poner_idioma("en")
    a.pantallas["ajustes"]._elegido(SimpleNamespace(files=[SimpleNamespace(path=str(f))]))
    tocar(dialogo(a), "Restore")
    assert idioma.actual() == queda == a.datos.ajuste("idioma")


def test_una_categoria_con_llaves_no_rompe_nada(abrir):  # noqa: F811
    a = abrir()
    c = a.datos.guardar_categoria("Raro {x} {", "otros", 1000, HOY)
    for cual in ("es", "en"):
        a.poner_idioma(cual)
        assert "Raro {x} {" in a.pantallas["apuntar"]._dicho(500, c)


def test_la_imagen_del_cierre_en_ingles(abrir):  # noqa: F811
    a = abrir()
    a.poner_idioma("en")
    r = cuentas.resumir(a.datos, a.mes, HOY)
    assert imagen.cierre(r)[:4] == b"\x89PNG"
    assert di("Lo demás") == "The rest"
