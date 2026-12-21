"""El motor: dinero, meses, fijos, metas y copias."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta

import pytest

import copia
import cuentas
import dinero
from datos import TABLAS, Datos, ocurre
from meses import INICIO_MAXIMO, corta, larga, mes_de, vecino

HOY = date(2026, 12, 21)


@pytest.fixture
def d(tmp_path):
    x = Datos(tmp_path / "t.db")
    yield x
    x.cerrar()


def cat(d, nombre="Compra", tope=30000):
    return d.guardar_categoria(nombre, "compra", tope, HOY)


# ── dinero ──


@pytest.mark.parametrize(
    ("texto", "cents"),
    [
        ("12", 1200), ("12,5", 1250), ("12,50", 1250), ("12.50", 1250), ("12.5", 1250), ("1.620", 162000),
        ("1.620,05", 162005), ("1620,5 €", 162050), (",5", 50), ("0,01", 1), ("1.234.567", None),
        ("", None), (None, None), ("abc", None), ("-5", None), ("1,234", None), ("12,", 1200), ("1.2.3", None),
    ],
)  # fmt: skip
def test_leer(texto, cents):
    assert dinero.leer(texto) == cents


def test_euros():
    assert dinero.euros(162050) == "1.620,50\u00a0€"
    assert dinero.euros(162000, corto=True) == "1.620\u00a0€"
    assert dinero.euros(-5) == "−0,05\u00a0€"
    assert dinero.euros(1250, corto=True) == "12,50\u00a0€"


def test_lo_editable_se_vuelve_a_leer_igual():
    for c in [1, 99, 100, 101, 1250, 100000, 162005, 99999999]:
        assert dinero.leer(dinero.editable(c)) == c


def test_el_teclado_nunca_escribe_algo_que_no_se_lea():
    azar = random.Random(1)
    for _ in range(300):
        t = ""
        for _ in range(12):
            t = dinero.teclear(t, azar.choice("0123456789,⌫"))
            assert t == "" or dinero.leer(t) is not None, t


# ── meses ──


def test_los_meses_cubren_todos_los_dias_una_sola_vez():
    for inicio in range(1, INICIO_MAXIMO + 1):
        dia = date(2027, 12, 1)
        while dia < date(2028, 4, 1):  # con un 29 de febrero
            m = mes_de(dia, inicio)
            assert m.contiene(dia)
            assert vecino(m, 1).ini == m.fin + timedelta(days=1)
            assert vecino(vecino(m, 1), -1) == m
            dia += timedelta(days=1)


def test_un_fijo_cae_exactamente_una_vez_en_cada_mes():
    for inicio in range(1, INICIO_MAXIMO + 1):
        m = mes_de(date(2027, 11, 15), inicio)
        for _ in range(16):
            for dia in range(1, 32):
                assert m.contiene(ocurre(dia, m))
            m = vecino(m, 1)


def test_el_mes_se_llama_como_el_que_se_vive():
    m = mes_de(HOY, 28)
    assert (m.nombre, m.anio, m.rango) == ("diciembre", 2026, "28 nov – 27 dic")
    enero = mes_de(date(2026, 12, 28), 28)
    assert (enero.nombre, enero.anio) == ("enero", 2027)
    assert [vecino(mes_de(HOY, 1), n).nombre for n in (0, 1, 2)] == ["diciembre", "enero", "febrero"]


def test_dias_que_quedan_cuenta_hoy():
    m = mes_de(HOY)
    assert m.dias_que_quedan(HOY) == 11
    assert m.dias_que_quedan(m.fin) == 1
    assert m.dias_que_quedan(date(2027, 1, 1)) == 0


def test_fechas_escritas():
    assert corta(HOY) == "21 dic"
    assert larga(HOY, HOY) == "Hoy"
    assert larga(date(2026, 12, 20), HOY) == "Ayer"
    assert larga(date(2026, 12, 14), HOY) == "Lunes 14 de diciembre"


# ── lo que queda ──


def test_queda_descuenta_lo_que_aun_no_ha_llegado(d):
    c = cat(d)
    d.guardar_fijo("ingreso", "Sueldo", 162000, 1, None, HOY)
    d.guardar_fijo("gasto", "Alquiler", 68500, 1, c, HOY)
    d.guardar_fijo("gasto", "Luz", 4000, 28, c, HOY)
    d.guardar_meta("Vacaciones", "viaje", 60000, 5000)
    assert d.poner_al_dia(HOY) == 2
    d.apuntar("gasto", 1250, HOY, categoria_id=c)
    r = cuentas.resumir(d, d.mes(HOY), HOY)
    assert (r.ingresos, r.gastos, r.por_pagar, r.por_ahorrar) == (162000, 69750, 4000, 5000)
    assert r.queda == 162000 - 69750 - 4000 - 5000
    assert r.al_dia == 7500  # 832,50 / 11 días = 75,68
    assert "75\u00a0€" in cuentas.frase(r)


def test_cobrar_o_pagar_un_fijo_no_cambia_lo_que_queda(d):
    c = cat(d)
    d.guardar_fijo("ingreso", "Sueldo", 162000, 25, None, HOY)
    d.guardar_fijo("gasto", "Luz", 4000, 28, c, HOY)
    antes = cuentas.resumir(d, d.mes(HOY), HOY).queda
    fin = date(2026, 12, 31)
    assert d.poner_al_dia(fin) == 2
    assert cuentas.resumir(d, d.mes(fin), fin).queda == antes == 158000


def test_ahorrar_lo_previsto_no_cambia_lo_que_queda(d):
    d.guardar_fijo("ingreso", "Sueldo", 100000, 1, None, HOY)
    m = d.guardar_meta("Moto", "coche", 7000, 5000)
    d.poner_al_dia(HOY)
    antes = cuentas.resumir(d, d.mes(HOY), HOY).queda
    d.apuntar("ahorro", 5000, HOY, meta_id=m)
    assert cuentas.resumir(d, d.mes(HOY), HOY).queda == antes == 95000
    # Al mes siguiente solo faltan 20 €, aunque la cuota sea de 50.
    ene = date(2027, 1, 2)
    assert cuentas.resumir(d, d.mes(ene), ene).por_ahorrar == 2000


def test_pasarse(d):
    c = cat(d)
    d.apuntar("ingreso", 10000, HOY)
    d.apuntar("gasto", 12300, HOY, categoria_id=c)
    r = cuentas.resumir(d, d.mes(HOY), HOY)
    assert (r.queda, r.al_dia, r.lleno, r.estado) == (-2300, 0, 0, cuentas.PASADO)
    assert "23\u00a0€" in cuentas.frase(r)


@pytest.mark.parametrize(
    ("gastado", "fijo", "tope", "estado"),
    [
        (6900, 0, 6000, "pasado"), (5700, 0, 6000, "cerca"), (4700, 0, 6000, "bien"), (6000, 0, 6000, "cerca"),
        (68500, 68500, 68500, "bien"), (68501, 68501, 68500, "pasado"), (999, 0, None, "bien"), (1, 0, 0, "pasado"),
    ],
)  # fmt: skip
def test_colores_de_una_categoria(gastado, fijo, tope, estado):
    from datos import Categoria

    assert cuentas.Linea(Categoria(1, "x", "x"), gastado, tope, fijo).estado == estado


# ── fijos ──


def test_un_fijo_no_se_apunta_dos_veces_ni_vuelve_si_lo_borras(d):
    c = cat(d)
    d.guardar_fijo("gasto", "Alquiler", 68500, 1, c, HOY)
    assert d.poner_al_dia(HOY) == 1
    assert d.poner_al_dia(HOY) == 0
    d.borrar(d.movimientos()[0].id)
    assert d.poner_al_dia(HOY) == 0
    assert d.movimientos() == []


def test_tres_meses_sin_abrir_la_app(d):
    c = cat(d)
    d.guardar_fijo("gasto", "Gimnasio", 3000, 31, c, HOY)
    assert d.poner_al_dia(date(2027, 3, 15)) == 3
    assert [m.fecha.isoformat() for m in reversed(d.movimientos())] == ["2026-12-31", "2027-01-31", "2027-02-28"]


@pytest.mark.parametrize("inicio", [1, 5, 28])
def test_cambiar_el_dia_de_un_fijo_nunca_cobra_dos_veces_el_mismo_mes(inicio):
    azar = random.Random(inicio)
    for n in range(25):
        d = Datos(":memory:")
        d.ajustar("inicio", str(inicio))
        c = cat(d)
        dia = HOY
        fid = d.guardar_fijo("gasto", "Luz", 100, azar.randint(1, 31), c, dia)
        while dia < date(2027, 5, 20):
            d.poner_al_dia(dia)
            if azar.random() < 0.15:
                d.guardar_fijo("gasto", "Luz", 100, azar.randint(1, 31), c, dia, fid)
                d.poner_al_dia(dia)
            dia += timedelta(days=1)
        m = d.mes(HOY)
        while m.fin < dia:
            assert len(d.movimientos(m)) == 1, (inicio, n, m.rango)
            m = vecino(m, 1)
        d.cerrar()


def test_quitar_un_fijo_deja_lo_apuntado(d):
    c = cat(d)
    fid = d.guardar_fijo("gasto", "Gimnasio", 3000, 1, c, HOY)
    d.poner_al_dia(HOY)
    d.quitar_fijo(fid)
    assert len(d.movimientos()) == 1
    assert d.poner_al_dia(date(2027, 2, 2)) == 0


# ── categorías ──


def test_cambiar_un_tope_no_cambia_los_meses_pasados(d):
    c = cat(d, tope=30000)
    ene = date(2027, 1, 10)
    d.guardar_categoria("Compra", "compra", 40000, ene, c)
    assert d.topes(d.mes(HOY))[c] == 30000
    assert d.topes(d.mes(ene))[c] == 40000
    assert d.topes(d.mes(date(2027, 5, 1)))[c] == 40000
    d.guardar_categoria("Compra", "compra", None, ene, c)
    assert d.topes(d.mes(ene))[c] is None


def test_el_tope_nuevo_vale_aunque_cambie_el_inicio_del_mes(d):
    c = cat(d, tope=30000)
    d.ajustar("inicio", "28")
    d.guardar_categoria("Compra", "compra", 50000, HOY, c)
    assert d.topes(d.mes(HOY))[c] == 50000


def test_quitar_una_categoria_con_gastos_conserva_el_historial(d):
    c, vacia = cat(d), cat(d, "Ocio")
    d.apuntar("gasto", 500, HOY, categoria_id=c)
    d.quitar_categoria(c)
    d.quitar_categoria(vacia)
    assert d.categorias() == []
    r = cuentas.resumir(d, d.mes(HOY), HOY)
    assert [(x.categoria.nombre, x.gastado) for x in r.lineas] == [("Compra", 500)]
    assert r.gastos == 500


# ── copia ──


def _llenar(d):
    c = cat(d)
    d.guardar_fijo("ingreso", "Sueldo", 162000, 1, None, HOY)
    d.guardar_fijo("gasto", "Alquiler", 68500, 1, c, HOY)
    m = d.guardar_meta("Moto", "coche", 100000, 5000)
    d.poner_al_dia(HOY)
    d.apuntar("ahorro", 5000, HOY, meta_id=m)
    d.apuntar("gasto", 1250, HOY, categoria_id=c, nota="=1+1; «pan»")
    d.ajustar("inicio", "5")


def _todo(d):
    return {t: [tuple(f) for f in d.leer(f"SELECT * FROM {t}")] for t in TABLAS}


def test_la_copia_vuelve_igual_en_otro_movil(d, tmp_path):
    _llenar(d)
    otro = Datos(tmp_path / "otro.db")
    cat(otro, "Esto se va")
    copia.restaurar(otro, copia.abrir(copia.exportar(d)))
    assert _todo(otro) == _todo(d)
    assert otro.poner_al_dia(HOY) == 0


@pytest.mark.parametrize(
    "crudo", [b"", b"hola", b"[]", b"{}", b'{"app":"ironflet"}', b'{"app":"cashflet","formato":9}']
)
def test_lo_que_no_es_una_copia_se_rechaza(crudo):
    with pytest.raises(copia.CopiaMala):
        copia.abrir(crudo)


@pytest.mark.parametrize(
    ("tabla", "campo", "valor"),
    [("movimientos", "tipo", "robo"), ("movimientos", "fecha", "ayer"), ("fijos", "dia", 99), ("fijos", "desde", "x")],
)
def test_una_copia_danada_no_toca_nada(d, tabla, campo, valor):
    _llenar(d)
    antes = _todo(d)
    mala = json.loads(copia.exportar(d))
    mala[tabla][0][campo] = valor
    with pytest.raises(copia.CopiaMala):
        copia.restaurar(d, mala)
    assert _todo(d) == antes


def test_la_hoja_de_calculo(d):
    _llenar(d)
    t = copia.hoja(d).decode("utf-8-sig").splitlines()
    assert t[0] == "Fecha;Tipo;Categoría;Cantidad;Nota"
    assert "2026-12-01;Gasto;Compra;-685,00;Alquiler" in t
    assert "2026-12-01;Ingreso;;1620,00;Sueldo" in t
    assert """2026-12-21;Gasto;Compra;-12,50;"'=1+1; «pan»\"""" in t


def test_si_algo_falla_a_medias_no_queda_nada_a_medias(d):
    with pytest.raises(ZeroDivisionError), d.escribir():
        cat(d)
        raise ZeroDivisionError
    assert d.categorias() == []
    assert cat(d)


# ── al azar: las cuentas cuadran siempre ──


@pytest.mark.parametrize("semilla", range(12))
def test_las_cuentas_cuadran_pase_lo_que_pase(semilla):
    azar = random.Random(semilla)
    d = Datos(":memory:")
    d.ajustar("inicio", str(azar.randint(1, 28)))
    cats = [cat(d, f"c{n}", azar.choice([None, 0, 5000, 30000])) for n in range(4)]
    metas = [d.guardar_meta("m", "viaje", 50000, 5000)]
    dia, esperado = HOY, {"gasto": 0, "ingreso": 0, "ahorro": 0}
    for _ in range(150):
        dia += timedelta(days=azar.choice([0, 0, 1, 3]))
        d.poner_al_dia(dia)
        que = azar.random()
        vivos = [m for m in d.movimientos() if m.tipo != "ahorro"]
        if que < 0.5:
            d.apuntar("gasto", azar.randint(1, 9000), dia, categoria_id=azar.choice(cats))
        elif que < 0.6:
            d.apuntar("ingreso", azar.randint(1, 90000), dia)
        elif que < 0.7:
            d.apuntar("ahorro", azar.randint(1, 3000), dia, meta_id=metas[0])
        elif que < 0.8 and vivos:
            d.borrar(azar.choice(vivos).id)
        elif que < 0.9 and vivos:
            m = azar.choice(vivos)
            d.corregir(m.id, azar.randint(1, 9000), dia, m.categoria_id, "x")
        else:
            d.guardar_fijo("gasto", "f", azar.randint(1, 5000), azar.randint(1, 31), azar.choice(cats), dia)
    dia += timedelta(days=40)
    d.poner_al_dia(dia)
    for m in d.movimientos():
        esperado[m.tipo] += m.cents
    visto = dict.fromkeys(esperado, 0)
    mes = d.mes(HOY)
    while mes.ini <= dia + timedelta(days=31):
        r = cuentas.resumir(d, mes, dia)
        visto["gasto"] += r.gastos
        visto["ingreso"] += r.ingresos
        visto["ahorro"] += r.ahorro
        assert sum(x.gastado for x in r.lineas) == r.gastos
        assert r.queda == r.entra - r.gastos - r.ahorro - r.por_pagar - r.por_ahorrar
        assert r.al_dia * max(1, r.dias) <= max(0, r.queda)
        mes = vecino(mes, 1)
    assert visto == esperado
    d.cerrar()
