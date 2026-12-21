"""Lo que le pasa a la gente: Bizums, seguros anuales, bonus, subidas de sueldo, móviles nuevos, dobles toques."""

from __future__ import annotations

import random
import sqlite3
import time
from datetime import date, timedelta
from types import SimpleNamespace

import flet as ft
import pytest

import copia
import cuentas
import imagen
import turno
from datos import Datos
from meses import vecino
from tests.test_pantallas import HOY, abrir, dialogo, pantalla, rellenar, tocar  # noqa: F401
from textos_cierre import dicho, filas

ENE = date(2027, 1, 10)


@pytest.fixture
def d():
    x = Datos(":memory:")
    yield x
    x.cerrar()


def cat(d, nombre="Compra", tope=30000):
    return d.guardar_categoria(nombre, "compra", tope, HOY)


def res(d, hoy=HOY):
    return cuentas.resumir(d, d.mes(hoy), hoy)


# ── me devuelven ──


def test_pago_la_cena_de_todos_y_me_hacen_bizum(d):
    c = cat(d, "Comer fuera", 9000)
    d.apuntar("ingreso", 100000, HOY)
    d.apuntar("gasto", 9600, HOY, categoria_id=c)
    assert res(d).lineas[0].estado == cuentas.PASADO
    d.apuntar("gasto", -6400, HOY, categoria_id=c)
    r = res(d)
    assert (r.gastos, r.ingresos, r.queda) == (3200, 100000, 96800)
    assert (r.lineas[0].gastado, r.lineas[0].estado) == (3200, cuentas.BIEN)
    assert "Compra" not in copia.hoja(d).decode("utf-8-sig")
    assert ";64,00;" in copia.hoja(d).decode("utf-8-sig")


def test_me_devuelven_lo_del_mes_pasado(d):
    """La categoría queda en negativo: ni se rompe la barra, ni el reparto, ni la imagen."""
    c, o = cat(d), cat(d, "Ocio")
    d.apuntar("gasto", -5000, HOY, categoria_id=c)
    r = res(d)
    assert r.lineas[0].parte == 0
    assert filas(r) == []
    imagen.cierre(r)
    d.apuntar("gasto", 1000, HOY, categoria_id=o)
    r = res(d)
    assert [(n, p) for n, _, p, _ in filas(r)] == [("Ocio", 1.0)]
    for con in (True, False):
        imagen.cierre(r, con_cantidades=con)


def test_me_devuelven_en_la_app_y_se_corrige(abrir):  # noqa: F811
    a = abrir()
    antes = cuentas.resumir(a.datos, a.mes, HOY).queda
    a.apuntar()
    tocar(a, "Me devuelven")
    tocar(a, "4")
    tocar(a, "0")
    tocar(a, "Comer fuera")
    assert cuentas.resumir(a.datos, a.mes, HOY).queda == antes + 4000
    a.ir("gastos")
    assert "+40,00 €" in pantalla(a) and "Devolución" in pantalla(a)
    tocar(a, "Devolución")
    assert "40 €" in pantalla(a)
    tocar(a, "Borrar cifra")
    tocar(a, "Guardar")
    assert cuentas.resumir(a.datos, a.mes, HOY).queda == antes + 400
    a.ir("cierre")


# ── lo que no es cada mes ──


def _fechas(d):
    return [m.fecha.isoformat() for m in reversed(d.movimientos())]


def test_el_seguro_una_vez_al_ano(d):
    c = cat(d)
    d.guardar_fijo("gasto", "Seguro", 48000, 15, c, HOY, cada=12, fase=2)  # marzo
    d.poner_al_dia(date(2029, 1, 1))
    assert _fechas(d) == ["2027-03-15", "2028-03-15"]
    assert d.pendientes(d.mes(HOY)) == []


def test_el_agua_cada_dos_meses_cambia_a_cada_tres(d):
    c = cat(d)
    f = d.guardar_fijo("gasto", "Agua", 5000, 20, c, HOY, cada=2, fase=2026 * 12 + 11)
    d.poner_al_dia(date(2027, 2, 25))
    assert _fechas(d) == ["2026-12-20", "2027-02-20"]
    d.guardar_fijo("gasto", "Agua", 7000, 20, c, date(2027, 2, 25), f, cada=3, fase=2027 * 12 + 4)
    d.poner_al_dia(date(2027, 9, 1))
    assert _fechas(d) == ["2026-12-20", "2027-02-20", "2027-05-20", "2027-08-20"]


@pytest.mark.parametrize("semilla", range(20))
def test_cambiar_de_ritmo_nunca_cobra_atras_ni_dos_veces(semilla):
    azar = random.Random(semilla)
    d = Datos(":memory:")
    d.ajustar("inicio", str(azar.choice([1, 15, 28])))
    c, dia = cat(d), HOY
    fid = d.guardar_fijo("gasto", "x", 100, 3, c, dia, cada=azar.choice([1, 2, 12]), fase=azar.randint(0, 11))
    vistos = 0
    while dia < date(2028, 3, 1):
        d.poner_al_dia(dia)
        if azar.random() < 0.05:
            cada = azar.choice([1, 2, 3, 6, 12])
            d.guardar_fijo("gasto", "x", 100, azar.randint(1, 31), c, dia, fid, cada=cada, fase=azar.randint(0, 11))
            d.poner_al_dia(dia)
        movs = d.movimientos()
        for m in movs[: len(movs) - vistos]:
            assert d.mes(m.fecha) == d.mes(dia), "ha cobrado un mes ya pasado"
        vistos = len(movs)
        dia += timedelta(days=1)
    m = d.mes(HOY)
    while m.fin < dia:
        assert len(d.movimientos(m)) <= 1
        m = vecino(m, 1)
    d.cerrar()


def test_poner_un_fijo_anual_desde_la_app(abrir):  # noqa: F811
    a = abrir()
    a.ir("fijos")
    tocar(a, "Añadir un gasto")
    x = dialogo(a)
    rellenar(x, nombre="Seguro", cantidad="480", día="15")
    tocar(x, "Un año")
    tocar(x, "Marzo")
    tocar(x, "Guardar")
    f = next(f for f in a.datos.fijos() if f.nombre == "Seguro")
    assert (f.cada, f.toca(2027, 3), f.toca(2027, 4)) == (12, True, False)
    assert "cada año, en marzo" in pantalla(a)
    tocar(a, "Seguro")
    x = dialogo(a)
    tocar(x, "Cada mes")
    tocar(x, "Guardar")
    assert next(f for f in a.datos.fijos() if f.nombre == "Seguro").cada == 1


# ── sueldo ──


def test_subida_de_sueldo_en_enero(d):
    d.ajustar("inicio", "28")
    f = d.guardar_fijo("ingreso", "Sueldo", 200000, 28, None, HOY)
    d.poner_al_dia(HOY)
    d.guardar_fijo("ingreso", "Sueldo", 260000, 28, None, HOY, f)  # me avisan antes de cobrar
    d.poner_al_dia(ENE)
    assert [m.cents for m in reversed(d.movimientos())] == [200000, 260000]


def test_dos_pagas_extra(d):
    d.guardar_fijo("ingreso", "Sueldo", 200000, 1, None, HOY)
    d.guardar_fijo("ingreso", "Paga extra", 200000, 15, None, HOY, cada=6, fase=5)
    d.poner_al_dia(date(2027, 12, 31))
    extra = [m.fecha.month for m in d.movimientos() if m.nota == "Paga extra"]
    assert sorted(extra) == [6, 12, 12]


def test_un_bonus_grande_cabe_en_todas_partes(abrir):  # noqa: F811
    a = abrir()
    a.datos.apuntar("ingreso", 2000000, HOY, nota="Bonus")
    for p in ("mes", "gastos", "cierre"):
        a.ir(p)
    r = cuentas.resumir(a.datos, a.mes, HOY)
    assert "21.620" in pantalla(a)
    imagen.cierre(r)


def test_cobro_distinto_cada_mes(abrir):  # noqa: F811
    a = abrir(llena=False)
    a.datos.ajustar("empezado", "1")
    c = cat(a.datos)
    a.datos.apuntar("gasto", 1000, HOY, categoria_id=c)
    a.ir("mes")
    t = pantalla(a)
    assert "Llevas gastado" in t and "10,00 €" in t and "pasado" not in t
    assert dicho(cuentas.resumir(a.datos, a.mes, HOY), True).startswith("Gastaste 10")
    tocar(a, "Apuntar un ingreso")
    tocar(a, "9")
    tocar(a, "Apuntar ingreso")
    assert "Te has pasado" in pantalla(a)
    a.mover_mes(-1)
    assert "Ese mes no apuntaste ningún ingreso." in pantalla(a)


# ── metas ──


def test_sacar_de_la_meta_se_nota(d):
    d.apuntar("ingreso", 100000, HOY)
    m = d.guardar_meta("Viaje", "viaje", 60000, 5000)
    d.apuntar("ahorro", 5000, HOY, meta_id=m)
    antes = res(d).queda
    d.apuntar("ahorro", -2000, HOY, meta_id=m)
    assert res(d).queda == antes + 2000


def test_gasto_lo_ahorrado_en_el_viaje(d):
    c = cat(d, "Viajes", None)
    d.apuntar("ingreso", 100000, HOY)
    m = d.guardar_meta("Viaje", "viaje", 60000, 0)
    d.apuntar("ahorro", 60000, HOY, meta_id=m)
    antes = cuentas.resumir(d, d.mes(ENE), ENE).queda
    d.apuntar("ahorro", -60000, ENE, meta_id=m)
    d.apuntar("gasto", 60000, ENE, categoria_id=c)
    assert cuentas.resumir(d, d.mes(ENE), ENE).queda == antes


# ── el reloj ──


def test_el_movil_tuvo_la_fecha_adelantada(d):
    c = cat(d)
    d.guardar_fijo("gasto", "Luz", 4000, 5, c, HOY)
    d.poner_al_dia(date(2030, 1, 1))
    assert len(d.movimientos()) == 37
    d.poner_al_dia(HOY)
    assert _fechas(d) == ["2026-12-05"]
    d.poner_al_dia(ENE)
    assert _fechas(d) == ["2026-12-05", "2027-01-05"]


def test_viajar_al_oeste_no_borra_lo_corregido(d):
    c = cat(d)
    d.guardar_fijo("gasto", "Luz", 4000, 22, c, HOY)
    d.poner_al_dia(HOY + timedelta(days=1))
    m = d.movimientos()[0]
    d.corregir(m.id, 4550, m.fecha, c, "Luz")
    d.poner_al_dia(HOY)
    assert d.movimientos()[0].cents == 4550


def test_pasa_la_medianoche_con_apuntar_abierto(abrir):  # noqa: F811
    a = abrir()
    a.reloj[0] = date(2026, 12, 31)
    a.al_volver()
    a.apuntar()
    tocar(a, "7")
    a.reloj[0] = date(2027, 1, 1)
    a.al_volver()
    assert "7 €" in pantalla(a)
    tocar(a, "Compra")
    assert a.datos.movimientos()[0].fecha == date(2027, 1, 1)
    assert a.mes.nombre == "enero"


# ── empezar ──


def test_empiezo_a_mitad_de_mes(abrir):  # noqa: F811
    a = abrir(llena=False)
    b = a.pantallas["bienvenida"]
    b.sueldo, b.dia = 162000, "1"
    b._crear({"Compra": 30000})
    a.ir("bienvenida")
    rellenar(a.zona, sin="431,50")
    tocar(a, "Listo")
    r = cuentas.resumir(a.datos, a.mes, HOY)
    assert r.queda == 162000 - 43150
    assert "Antes de empezar" in pantalla(a)
    assert [c.nombre for c in a.datos.categorias()] == ["Compra"]
    a.apuntar()
    assert "Antes de empezar" not in pantalla(a)


def test_movil_nuevo_restauro_desde_la_primera_pantalla(abrir, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ft.FilePicker, "pick_files", lambda *x, **k: None)
    viejo, nuevo = abrir(), abrir(llena=False)
    f = tmp_path / "c.json"
    f.write_bytes(copia.exportar(viejo.datos))
    tocar(nuevo, "Ya tengo una copia")
    nuevo.pantallas["ajustes"]._elegido(SimpleNamespace(files=[SimpleNamespace(path=str(f))]))
    tocar(dialogo(nuevo), "Restaurar")
    assert nuevo.actual == "mes" and nuevo.datos.ajuste("empezado")
    assert copia.hoja(nuevo.datos) == copia.hoja(viejo.datos)


def test_actualizar_desde_la_1_0_0_no_pierde_nada(tmp_path):
    f = tmp_path / "v1.db"
    con = sqlite3.connect(f)
    con.executescript(
        "CREATE TABLE fijos (id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, nombre TEXT NOT NULL, cents INTEGER NOT NULL,"
        " dia INTEGER NOT NULL, categoria_id INTEGER, desde TEXT NOT NULL);"
        "INSERT INTO fijos VALUES (1, 'ingreso', 'Sueldo', 162000, 1, NULL, '2026-12-01');"
    )
    con.close()
    for _ in range(2):
        d = Datos(f)
        assert (d.fijos()[0].cada, d.fijos()[0].cents) == (1, 162000)
        d.poner_al_dia(ENE)
        assert len(d.movimientos()) == 2
        d.cerrar()


def test_una_copia_de_la_1_0_0_se_restaura(d):
    d.guardar_fijo("ingreso", "Sueldo", 162000, 1, None, HOY)
    x = copia.abrir(copia.exportar(d))
    for f in x["fijos"]:
        del f["cada"], f["fase"]
    copia.restaurar(d, x)
    assert d.fijos()[0].cada == 1


# ── dedos ──


def _por_la_fila(app, *eventos):
    """Los toques como llegan de verdad: por `run_thread`, a hilos."""
    from concurrent.futures import ThreadPoolExecutor

    turno.en_fila(app.page)
    fila: ThreadPoolExecutor = app.page._Page__executor
    # El bucle de asyncio no gira en los tests: se manda directo a la fila, con el mismo filtro.
    for control in eventos:
        e = SimpleNamespace(control=control)
        fila.submit(lambda e=e: turno.vale(e) and e.control.on_click(e))
    fila.shutdown(wait=True)


def _boton(app, t):
    from tests.test_pantallas import textos, todos

    vale = [x for x in todos(app.zona) if isinstance(x, ft.Container) and x.on_click and t in textos(x).split("\n")]
    return min(vale, key=lambda x: sum(1 for _ in todos(x)))


def test_doble_toque_en_la_categoria_apunta_una_vez(abrir):  # noqa: F811
    a = abrir()
    a.apuntar()
    tocar(a, "3")
    antes = len(a.datos.movimientos())
    b = _boton(a, "Ocio")
    _por_la_fila(a, b, b, b)
    assert len(a.datos.movimientos()) == antes + 1


def test_teclear_muy_deprisa_no_pierde_cifras(abrir):  # noqa: F811
    a = abrir()
    a.apuntar()
    _por_la_fila(a, *[_boton(a, x) for x in "123456"])
    assert a.pantallas["apuntar"].escrito == "123456"


def test_doble_toque_en_guardar_de_la_meta(abrir):  # noqa: F811
    a = abrir()
    a.ir("metas")
    b = _boton(a, "Guardar 25 €")
    _por_la_fila(a, b, b)
    assert next(m for m in a.datos.metas() if m.nombre == "Móvil nuevo").guardado == 17500


def test_doble_toque_en_guardar_de_un_dialogo(abrir):  # noqa: F811
    a = abrir()
    a.ir("categorias")
    tocar(a, "Nueva categoría")
    x = dialogo(a)
    tocar(x, "Guardar")  # sin nombre: no se cierra y se puede volver a intentar
    rellenar(x, nombre="Libros")
    tocar(x, "Guardar")
    tocar(x, "Guardar")
    assert [c.nombre for c in a.datos.categorias()].count("Libros") == 1


def test_no_hay_dos_categorias_con_el_mismo_nombre(abrir):  # noqa: F811
    a = abrir()
    a.ir("categorias")
    tocar(a, "Nueva categoría")
    x = dialogo(a)
    rellenar(x, nombre="  compra ")
    tocar(x, "Guardar")
    assert x.open


def test_apuntar_con_el_movil_girado(abrir):  # noqa: F811
    a = abrir()
    a.apuntar()
    tocar(a, "8")
    a.page._set_attr("width", "850")
    a.page._set_attr("height", "390")
    a.al_girar()
    assert "8 €" in pantalla(a) and "Comer fuera" in pantalla(a)
    tocar(a, "Compra")
    assert a.datos.movimientos()[0].cents == 800


# ── tres años de uso ──


def test_tres_anos_de_datos_van_rapido(abrir):  # noqa: F811
    a = abrir()
    c = a.datos.categorias()
    azar = random.Random(3)
    with a.datos.escribir():
        for _n in range(6000):
            f = HOY - timedelta(days=azar.randint(0, 1095))
            a.datos.apuntar("gasto", azar.randint(50, 9000), f, categoria_id=azar.choice(c).id)
    t = time.perf_counter()
    a.ir("mes")
    a.ir("cierre")
    a.ir("ajustes")
    assert time.perf_counter() - t < 1.5
    assert len(copia.abrir(copia.exportar(a.datos))["movimientos"]) > 6000


def test_un_ano_entero_con_sueldo_bonus_y_de_todo():
    """Cobro el 28, me suben en enero, bonus en marzo, seguro anual, Bizums y meta. El dinero cuadra al céntimo."""
    azar = random.Random(11)
    d = Datos(":memory:")
    d.ajustar("inicio", "28")
    cats = [cat(d, n, t) for n, t in (("Compra", 35000), ("Ocio", 20000), ("Casa", None))]
    sueldo = d.guardar_fijo("ingreso", "Sueldo", 250000, 28, None, HOY)
    d.guardar_fijo("gasto", "Alquiler", 90000, 1, cats[2], HOY)
    d.guardar_fijo("gasto", "Seguro de casa", 21000, 10, cats[2], HOY, cada=12, fase=4)
    meta = d.guardar_meta("Colchón", "ahorro", 300000, 30000)
    dia, a_mano = HOY, 0
    while dia < date(2027, 12, 28):
        d.poner_al_dia(dia)
        if dia == date(2027, 1, 5):
            d.guardar_fijo("ingreso", "Sueldo", 330000, 28, None, dia, sueldo)
        if dia == date(2027, 3, 15):
            d.apuntar("ingreso", 1000000, dia, nota="Bonus")
        if dia.day == 2:
            antes = cuentas.resumir(d, d.mes(dia), dia).queda
            cents = cuentas.ahorro_pendiente(d.metas(), cuentas.aportado_en(d, d.mes(dia)))
            if cents:
                d.apuntar("ahorro", cents, dia, meta_id=meta)
            assert cuentas.resumir(d, d.mes(dia), dia).queda == antes
        for _ in range(azar.randint(0, 3)):
            n = azar.randint(100, 6000) * azar.choice([1, 1, 1, 1, -1])
            d.apuntar("gasto", n, dia, categoria_id=azar.choice(cats))
            a_mano += n
        dia += timedelta(days=1)
    movs = d.movimientos()
    assert sum(m.cents for m in movs if m.nota == "Sueldo") == 2 * 250000 + 11 * 330000
    assert [m.fecha for m in movs if m.nota == "Seguro de casa"] == [date(2027, 5, 10)]
    assert sum(1 for m in movs if m.nota == "Alquiler") == 13
    assert d.metas()[0].guardado == 300000
    entra = sum(m.cents for m in movs if m.tipo == "ingreso")
    sale = sum(m.cents for m in movs if m.tipo == "gasto")
    assert sale == a_mano + 13 * 90000 + 21000
    neto, mes = 0, d.mes(HOY)
    while mes.ini < dia:
        r = cuentas.resumir(d, mes, dia)
        neto += r.ingresos - r.gastos
        mes = vecino(mes, 1)
    assert neto == entra - sale
    d.cerrar()


def test_los_avisos_del_movil_llegan_siempre(abrir):  # noqa: F811
    """Girar y volver de otra app: por el mismo camino que en el móvil, con `main()` y un bucle de verdad."""
    import asyncio

    import flet as ft
    from flet.core.event import Event

    import main
    from tests.test_pantallas import Movil

    async def prueba():
        page = ft.Page(Movil(), "p", asyncio.get_running_loop())
        visto = []
        turno.en_fila(page)
        page.on_resized = lambda e: visto.append("girar")
        page.on_app_lifecycle_state_change = lambda e: visto.append("volver")
        vista = page.views[0]
        vista.on_confirm_pop = lambda e: visto.append("atrás")
        page.add(ft.Text("x"))
        await page.on_event_async(Event("page", "resized", '{"width": 850, "height": 390}'))
        await page.on_event_async(Event("page", "app_lifecycle_state_change", "resume"))
        await page.on_event_async(Event(vista.uid, "confirm_pop", ""))
        await asyncio.sleep(0.3)
        return visto

    assert main  # el módulo carga entero
    assert sorted(asyncio.run(prueba())) == ["atrás", "girar", "volver"]


def test_un_mes_pasado_vacio_no_te_pide_apuntar(abrir):  # noqa: F811
    a = abrir(llena=False)
    a.datos.ajustar("empezado", "1")
    a.ir("gastos")
    assert "Lo que apuntes este mes" in pantalla(a)
    a.mover_mes(-1)
    assert "Ese mes no apuntaste nada." in pantalla(a)


def test_la_web_de_ajustes_no_depende_del_dominio_propio():
    from pantallas import ajustes

    assert ajustes.WEB.startswith("https://kalexnolasco.github.io/")
