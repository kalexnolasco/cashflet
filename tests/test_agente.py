"""El agente de punta a punta: servicio de verdad por HTTP, app de verdad y encargos que van y vuelven."""

from __future__ import annotations

import http.client
import json
import stat
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agente"))

import almacen
import informes
import servidor

import copia
import cuentas
import muestra
import ordenes
from datos import Datos
from tests.test_pantallas import HOY, abrir, dialogo, pantalla, rellenar, tocar  # noqa: F401

RAIZ = Path(__file__).resolve().parent.parent


class Pc:
    def __init__(self, donde: Path):
        self.reloj = [time.time()]
        self.almacen = almacen.Almacen(donde, lambda: self.reloj[0])
        self.servidor = servidor.abrir(servidor.Servicio(self.almacen, lambda: HOY), "127.0.0.1", 0)
        self.direccion = f"127.0.0.1:{self.servidor.server_port}"

    def pedir(self, metodo, ruta, cuerpo=None, clave=None):
        con = http.client.HTTPConnection(self.direccion, timeout=5)
        clave = self.almacen.clave_agente() if clave is None else clave
        crudo = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode() if cuerpo is not None else None
        con.request(metodo, ruta, crudo, {"Authorization": f"Bearer {clave}"})
        r = con.getresponse()
        t = r.read().decode()
        con.close()
        return r.status, json.loads(t) if "json" in r.headers["Content-Type"] else t

    def apuntar(self, **c):
        return self.pedir("POST", "/movimientos", c)

    def movs(self, q=""):
        return self.pedir("GET", f"/movimientos{q}")[1]["movimientos"]


@pytest.fixture
def pc(tmp_path):
    x = Pc(tmp_path)
    yield x
    x.servidor.shutdown()
    x.servidor.server_close()
    x.almacen.cerrar()


@pytest.fixture
def movil(abrir, pc, monkeypatch):  # noqa: F811
    """La app conectada. Sin hilos: `lanzar` hace en el momento lo que en el móvil va por detrás."""
    import sincro

    def en_el_momento(self):
        if self.conectado and not getattr(self, "dentro", False):
            self.dentro = True
            try:
                while pendientes := self.enviar():
                    self.hacer(pendientes)
                    if self.app.actual not in sincro.TRANQUILAS:
                        break
            finally:
                self.dentro = False

    monkeypatch.setattr(sincro.Sincro, "lanzar", en_el_momento)
    a = abrir()
    conectar(a, pc)
    return a


def conectar(a, pc):
    a.ir("ajustes")
    tocar(a, "Mi agente")
    rellenar(dialogo(a), dirección=pc.direccion, código=pc.almacen.nuevo_codigo())
    tocar(dialogo(a), "Conectar")


def queda(a):
    return cuentas.resumir(a.datos, a.datos.mes(HOY), HOY).queda


# ── ida y vuelta ──


def test_un_gasto_del_agente_llega_una_vez_marcado_y_se_deshace(movil, pc):
    antes = queda(movil)
    codigo, r = pc.apuntar(euros="12,50", categoria="comer FUERA", nota="Menú")
    assert (codigo, r["hecho"]) == (200, True)
    assert pc.movs()[0]["en_el_movil"] is False
    assert queda(movil) == antes
    movil.al_volver()
    assert queda(movil) == antes - 1250
    for _ in range(3):
        movil.al_volver()
    assert queda(movil) == antes - 1250
    movil.ir("gastos")
    assert "Menú · Agente" in pantalla(movil)
    m = pc.movs()[0]
    assert (m["nota"], m["en_el_movil"], m["del_agente"], m["id"][0]) == ("Menú", True, True, "m")
    movil.datos.borrar(int(m["id"][1:]))
    movil.refrescar()
    assert queda(movil) == antes
    assert "Menú" not in [x["nota"] for x in pc.movs()]


def test_si_se_pierde_la_respuesta_no_se_apunta_dos_veces(movil, pc):
    antes = queda(movil)
    pc.apuntar(euros=5, categoria="Ocio")
    encargos = movil.sincro.enviar()
    movil.sincro.dentro = True  # el PC no se entera de que se hizo
    movil.sincro.hacer(encargos)
    movil.sincro.hacer(encargos)
    movil.sincro.dentro = False
    movil.al_volver()
    assert queda(movil) == antes - 500
    assert pc.almacen.cuantas_pendientes == 0


def test_corregir_y_borrar_lo_que_ya_esta_y_lo_que_aun_no_ha_llegado(movil, pc):
    antes = queda(movil)
    oid = pc.apuntar(euros=10, categoria="Ocio", nota="a")[1]["id"]
    assert pc.pedir("PATCH", f"/movimientos/{oid}", {"euros": 20, "categoria": "Compra"})[0] == 200
    assert pc.movs()[0]["euros"] == "20 €"
    movil.al_volver()
    assert queda(movil) == antes - 2000
    # El agente sigue usando el id de antes de que llegara.
    assert pc.pedir("PATCH", f"/movimientos/{oid}", {"nota": "b"})[0] == 200
    movil.al_volver()
    m = next(x for x in pc.movs() if x["nota"] == "b")
    assert pc.pedir("DELETE", f"/movimientos/{m['id']}")[0] == 409
    assert pc.pedir("DELETE", f"/movimientos/{m['id']}?confirmado=si")[0] == 200
    movil.al_volver()
    assert queda(movil) == antes


def test_no_toca_un_apunte_que_ha_cambiado(movil, pc):
    m = next(x for x in pc.movs() if x["nota"] == "Pan y fruta")
    pc.pedir("DELETE", f"/movimientos/{m['id']}?confirmado=si")
    mid = int(m["id"][1:])
    v = movil.datos.movimiento(mid)
    movil.datos.corregir(mid, 999, v.fecha, v.categoria_id, v.nota)
    movil.al_volver()
    assert movil.datos.movimiento(mid).cents == 999
    e = pc.pedir("GET", "/estado")[1]
    assert e["encargos_que_faltan_por_llegar_al_movil"] == 0
    assert "ha cambiado" in e["encargos_rechazados"][0]["motivo"]


def test_mientras_se_teclea_un_gasto_no_se_cruza_nada(movil, pc):
    antes = queda(movil)
    movil.apuntar()
    tocar(movil, "7")
    pc.apuntar(euros=5, categoria="Ocio")
    movil.al_volver()
    assert movil.pantallas["apuntar"].escrito == "7"
    assert queda(movil) == antes
    tocar(movil, "Compra")
    assert queda(movil) == antes - 700 - 500


def test_metas_devoluciones_e_ingresos(movil, pc):
    antes = {m.nombre: m.guardado for m in movil.datos.metas()}
    q = queda(movil)
    assert pc.apuntar(euros=30, tipo="ahorro", meta="movil nuevo")[0] == 200
    assert pc.apuntar(euros=10, tipo="sacar", meta="Vacaciones")[0] == 200
    assert pc.apuntar(euros=9999, tipo="sacar", meta="Vacaciones")[0] == 422
    assert pc.apuntar(euros=8, tipo="devolucion", categoria="Comer fuera")[0] == 200
    assert pc.apuntar(euros=100, tipo="ingreso", nota="Wallapop")[0] == 200
    movil.al_volver()
    ahora = {m.nombre: m.guardado for m in movil.datos.metas()}
    assert ahora["Móvil nuevo"] - antes["Móvil nuevo"] == 3000
    assert ahora["Vacaciones"] - antes["Vacaciones"] == -1000
    assert queda(movil) > q


def test_sin_pc_la_app_sigue_igual(movil, pc):
    pc.servidor.shutdown()
    pc.servidor.server_close()
    antes = queda(movil)
    movil.apuntar()
    tocar(movil, "9")
    tocar(movil, "Compra")
    assert queda(movil) == antes - 900
    movil.ir("ajustes")
    assert "Tu ordenador no contesta" in pantalla(movil)


def test_otro_movil_sustituye_al_anterior(movil, pc, abrir):  # noqa: F811
    otro = abrir()
    conectar(otro, pc)
    assert otro.sincro.conectado
    movil.al_volver()
    movil.ir("ajustes")
    assert "Hay que conectarlo otra vez" in pantalla(movil)


def test_un_movil_vacio_no_hace_perder_la_copia_buena(movil, pc, abrir):  # noqa: F811
    buenos = len(movil.datos.movimientos())
    otro = abrir(False)
    otro.datos.ajustar("empezado", "1")
    otro.refrescar()
    conectar(otro, pc)
    apartada = list((pc.almacen.donde / "copias").glob("antes-*.json"))
    assert len(json.loads(apartada[0].read_bytes())["movimientos"]) == buenos


def test_la_clave_no_sale_en_la_copia_de_seguridad(movil, pc):
    clave = movil.sincro._dato("clave")
    assert len(clave) > 30
    assert clave.encode() not in copia.exportar(movil.datos)
    for f in pc.almacen.donde.rglob("*"):
        if f.is_file():
            assert clave.encode() not in f.read_bytes(), f
            assert stat.S_IMODE(f.stat().st_mode) & 0o077 == 0 or f.name.startswith("servicio.db-"), f


def test_restaurar_una_copia_no_repite_encargos(movil, pc):
    vieja = copia.abrir(copia.exportar(movil.datos))
    pc.apuntar(euros=5, categoria="Ocio")
    movil.al_volver()
    copia.restaurar(movil.datos, vieja)
    antes = queda(movil)
    movil.al_volver()
    movil.refrescar()
    assert queda(movil) == antes
    assert movil.sincro.es_del_agente() == set()


def test_desconectar(movil):
    movil.ir("ajustes")
    tocar(movil, "Mi agente")
    tocar(dialogo(movil), "Quitar")
    assert not movil.sincro.conectado
    assert "Conéctala con tu ordenador" in pantalla(movil)


# ── la puerta ──


def test_sin_clave_no_se_entra(pc):
    for ruta in ("/estado", "/resumen", "/informe", "/movimientos", "/categorias"):
        assert pc.pedir("GET", ruta, clave="")[0] == 401
        assert pc.pedir("GET", ruta, clave="ñ")[0] == 401
    assert pc.pedir("POST", "/sincronizar", {"copia": {}})[0] == 401  # la del agente no vale de móvil
    assert pc.pedir("GET", "/llms.txt", clave="")[0] == 200
    assert pc.pedir("GET", "/resumen")[0] == 409  # aún no hay datos


def test_el_codigo_vale_una_vez_caduca_y_se_quema(pc):
    c = pc.almacen.nuevo_codigo()
    assert pc.almacen.emparejar(f"{c[:4]} {c[4:]}")
    assert pc.almacen.emparejar(c) is None
    c = pc.almacen.nuevo_codigo()
    pc.reloj[0] += 601
    assert pc.almacen.emparejar(c) is None
    c = pc.almacen.nuevo_codigo()
    malo = f"{(int(c) + 1) % 10**8:08d}"
    for _ in range(5):
        assert pc.pedir("POST", "/emparejar", {"codigo": malo})[0] == 403
    assert pc.almacen.emparejar(c) is None


def test_peticiones_raras(movil, pc):
    n = len(pc.movs("?mes=todos"))
    for malo in (
        {}, {"euros": 0, "categoria": "Ocio"}, {"euros": -5, "categoria": "Ocio"}, {"euros": 1.234, "categoria": "Ocio"},
        {"euros": True, "categoria": "Ocio"}, {"euros": "doce", "categoria": "Ocio"}, {"euros": 1e400, "categoria": "Ocio"},
        {"euros": 5}, {"euros": 5, "categoria": "Barcos"}, {"euros": 5, "categoria": "Ocio", "fecha": "ayer mismo"},
        {"euros": 5, "categoria": "Ocio", "fecha": "2027-05-01"}, {"euros": 5, "categoria": "Ocio", "tipo": "robo"},
    ):  # fmt: skip
        codigo, r = pc.apuntar(**malo)
        assert codigo in (400, 422), (malo, codigo)
        assert r["error"]
    assert "Comer fuera" in pc.apuntar(euros=5, categoria="Barcos")[1]["error"]
    for crudo in (b"{", b"[]", b"\xff", b"[" * 5000):
        assert pc.pedir("POST", "/movimientos", crudo)[0] == 400
    for ruta in ("/movimientos/m999999", "/movimientos/x1", "/nada", "/movimientos/m1/../2"):
        assert pc.pedir("PATCH", ruta, {"euros": 1})[0] == 404
    assert pc.pedir("GET", "/resumen?mes=2026-13")[0] == 400
    assert len(pc.movs("?mes=todos")) == n


def test_repetir_con_la_misma_clave_no_apunta_dos_veces(movil, pc):
    a = pc.apuntar(euros=5, categoria="Ocio", clave="tg-81")
    b = pc.apuntar(euros=5, categoria="Ocio", clave="tg-81")
    assert a == b
    assert pc.almacen.cuantas_pendientes == 1


def test_una_copia_rota_no_pisa_la_buena(movil, pc):
    clave = movil.sincro._dato("clave")
    buena = (pc.almacen.donde / "copia.json").read_bytes()
    for mala in (None, {}, {"app": "cashflet", "formato": 1}):
        r = pc.pedir("POST", "/sincronizar", {"copia": mala, "hechas": {}, "marcas": {}}, clave)
        assert r[0] == 422
    assert (pc.almacen.donde / "copia.json").read_bytes() == buena


# ── lo que se lee ──


def test_el_resumen_dice_lo_mismo_que_la_app(movil, pc):
    r = cuentas.resumir(movil.datos, movil.datos.mes(HOY), HOY)
    j = pc.pedir("GET", "/resumen")[1]
    assert j["queda"] == informes.dinero(r.queda)
    assert j["frase"] == cuentas.frase(r).replace(" ", " ")
    t = pc.pedir("GET", "/informe?mes=anterior")[1]
    assert t.startswith("Noviembre 2026\n")
    assert "Compra: " in t


def test_el_mes_se_pide_por_su_nombre():
    for inicio in range(1, 29):
        d = Datos(":memory:")
        d.ajustar("inicio", inicio)
        v = almacen.Vista(d)
        for n in range(1, 13):
            m = informes.mes_pedido(v, f"2026-{n:02d}", HOY)
            nombre = (m.anio, m.nombre) == (2026, informes.NOMBRES[n - 1])
            # Empezando el 16, ningún mes ocupa más días de febrero que de otro: vale el que tiene su día 15.
            assert nombre or m.contiene(date(2026, n, 15)), (inicio, n)
        d.cerrar()


def test_los_avisos_salen_una_vez_y_a_buena_hora(movil, pc):
    dichos = []
    hoy = datetime(2026, 12, 21, 10)  # lunes

    def repasar(cuando, vale=True):
        return servidor.repasar(pc.almacen, cuando, lambda t: dichos.append(t) or vale)

    assert repasar(hoy.replace(hour=3)) == 0
    assert repasar(hoy, vale=False) == 0  # Telegram falló: se prueba otra vez
    assert repasar(hoy) >= 2
    assert "Comer fuera: te has pasado" in dichos[-1]
    assert "La semana pasada gastaste" in dichos[-1]
    assert repasar(hoy) == 0
    assert repasar(datetime(2026, 12, 27, 10)) >= 1
    assert "Mañana llega Luz: 42 €." in dichos[-1]
    assert repasar(datetime(2027, 1, 1, 10)) >= 1
    assert "Cierre de mes. Diciembre 2026" in dichos[-1]


def test_si_los_datos_son_viejos_lo_dice(movil, pc):
    pc.reloj[0] = datetime(2026, 12, 21, 9).timestamp()
    movil.sincro.lanzar()
    dichos = []
    servidor.repasar(pc.almacen, datetime(2026, 12, 27, 10), lambda t: dichos.append(t) or True)
    assert "Son datos del 21 dic" in dichos[0]


# ── el APK público ──


def test_la_version_publica_no_lleva_nada_de_esto():
    t = (RAIZ / "pyproject.toml").read_text()
    assert '"android.permission.INTERNET" = false' in t
    for f in ("agente", "sincro.py", "ordenes.py"):
        assert f'"{f}"' in t
    for f in RAIZ.glob("**/*.py"):
        if f.parent.name in ("agente", "tests", "scripts", "web") or ".venv" in f.parts or "build" in f.parts:
            continue
        if f.name not in ("sincro.py", "main.py"):
            assert "sincro import" not in f.read_text(encoding="utf-8")


def test_sin_sincro_la_app_es_la_de_siempre(abrir, monkeypatch):  # noqa: F811
    import main

    monkeypatch.setattr(main, "CON_AGENTE", False)
    a = abrir()
    for p in a.pantallas:
        if p != "bienvenida":
            a.ir(p)
    a.ir("ajustes")
    assert "Mi agente" not in pantalla(a)
    assert "no tiene permiso para usar internet" in pantalla(a)


def test_encargos_sobre_datos_sueltos():
    d = Datos(":memory:")
    muestra.llenar(d, HOY)
    o = {"hacer": "apuntar", "tipo": "gasto", "cents": 100, "fecha": HOY.isoformat(), "categoria": "ocio"}
    m = d.movimiento(ordenes.aplicar(d, o, HOY, lambda _: None))
    assert (m.cents, m.fecha) == (100, HOY)
    with pytest.raises(ordenes.Rechazado):
        ordenes.aplicar(d, {"hacer": "volar"}, HOY, lambda _: None)
    with pytest.raises(ordenes.Rechazado):
        ordenes.aplicar(d, {**o, "fecha": (HOY + timedelta(days=1)).isoformat()}, HOY, lambda _: None)
    assert date.fromisoformat(o["fecha"]) == HOY
    d.cerrar()
