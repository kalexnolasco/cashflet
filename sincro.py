"""La conexión con el servicio de `agente/`, para la versión personal. El APK público no lleva este archivo.

El móvil manda: envía su copia, recoge los encargos del agente, los aplica una sola vez y envía la copia nueva. La red va
en su propio hilo y sin prisas: si el PC no está, la app funciona igual y ya se pondrá al día.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import re
import threading
from datetime import datetime

import flet as ft

import copia
import ordenes
from datos import Datos
from dinero import euros
from meses import larga
from pantallas.comun import aviso, campo, dialogo, error_en
from theme import C, texto

PUERTO = 8797
#: Donde un cambio por detrás no pisa lo que se está escribiendo.
TRANQUILAS = ("mes", "gastos", "metas", "ajustes", "cierre", "categorias", "fijos")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS conexion (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS encargos (n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, mov INTEGER, error TEXT);
CREATE TRIGGER IF NOT EXISTS encargo_borrado AFTER DELETE ON movimientos
    BEGIN UPDATE encargos SET mov = NULL WHERE mov = OLD.id; END;
"""


class SinConexion(Exception):
    """El PC no contesta."""


class YaNoVale(Exception):
    """El servicio no reconoce a este móvil, o el código no es bueno."""


def leer_direccion(t: str) -> tuple[str, int] | None:
    m = re.fullmatch(r"(?:http://)?([A-Za-z0-9.-]+)(?::(\d{1,5}))?/?", (t or "").strip())
    if not m or not 0 < int(m[2] or PUERTO) < 65536:
        return None
    return m[1], int(m[2] or PUERTO)


def pedir(direccion: str, ruta: str, cuerpo: dict, clave: str = "") -> dict:
    sitio, puerto = leer_direccion(direccion) or ("", 0)
    con = http.client.HTTPConnection(sitio, puerto, timeout=8)
    try:
        con.request(
            "POST",
            ruta,
            json.dumps(cuerpo, ensure_ascii=False).encode(),
            {"Content-Type": "application/json", "Authorization": f"Bearer {clave}"},
        )
        r = con.getresponse()
        crudo = r.read()
        if r.status in (401, 403):
            raise YaNoVale
        if r.status != 200:
            raise SinConexion(f"El servicio contesta {r.status}")
        return json.loads(crudo)
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise SinConexion(str(exc)) from exc
    finally:
        con.close()


class Sincro:
    def __init__(self, app):
        self.app = app
        self.datos: Datos = app.datos
        with self.datos.escribir() as c:
            for orden in re.split(r";\n(?=CREATE)", ESQUEMA.strip()):
                c.execute(orden)
        self._cerrojo = threading.Lock()
        self._en_marcha = self._otra = False
        self._visto = -1  # hasta qué cambio de la base sabe el PC
        self.fallo = ""

    # ── lo que se guarda (fuera de la copia de seguridad: aquí va la clave) ──
    def _dato(self, clave: str) -> str:
        f = self.datos.leer("SELECT valor FROM conexion WHERE clave = ?", clave)
        return f[0][0] if f else ""

    def _poner(self, **valores) -> None:
        with self.datos.escribir() as c:
            c.executemany("INSERT OR REPLACE INTO conexion VALUES (?, ?)", list(valores.items()))

    @property
    def conectado(self) -> bool:
        return bool(self._dato("clave"))

    def es_del_agente(self) -> set[int]:
        return {f[0] for f in self.datos.leer("SELECT mov FROM encargos WHERE mov IS NOT NULL")}

    # ── sincronizar ──
    def si_hace_falta(self) -> None:
        """Se llama al pintar cada pantalla: solo sale a la red si ha cambiado algo."""
        if self.app.actual in TRANQUILAS and self._cambios() != self._visto:
            self.lanzar()

    def _cambios(self) -> int:
        with self.datos.escribir() as c:
            return c.total_changes

    def lanzar(self) -> None:
        if not self.conectado or not self.datos.ajuste("empezado"):
            return
        with self._cerrojo:
            if self._en_marcha:
                self._otra = True
                return
            self._en_marcha = True
        threading.Thread(target=self._trabajar, name="sincro", daemon=True).start()

    def _trabajar(self) -> None:
        while True:
            pendientes = []
            with contextlib.suppress(Exception):  # la base se cierra si Android recrea la app
                pendientes = self.enviar()
            with self._cerrojo:
                otra, self._otra = self._otra, False
                if not otra or pendientes:
                    self._en_marcha = False
                    break
        if pendientes:
            # Se aplican en la fila de los toques: así no se cruzan con lo que se esté tocando.
            self.app.page.run_thread(self.hacer, pendientes)
        elif self.app.actual == "ajustes":
            self.app.page.run_thread(self._repintar_ajustes)

    def _repintar_ajustes(self) -> None:
        if self.app.actual == "ajustes":
            self.app.refrescar()

    def enviar(self) -> list[dict]:
        """Manda la copia y devuelve los encargos que esperan."""
        with self.datos.escribir() as c:  # todo de una vez: que no cambie nada entre una tabla y otra
            visto = c.total_changes
            cuerpo = {
                "copia": json.loads(copia.exportar(self.datos)),
                "hechas": {
                    f["id"]: {"error": f["error"]} if f["error"] else {"ok": True}
                    for f in self.datos.leer("SELECT * FROM encargos ORDER BY n DESC LIMIT 500")
                },
                "marcas": {
                    f["id"]: f["mov"] for f in self.datos.leer("SELECT id, mov FROM encargos WHERE mov IS NOT NULL")
                },
            }
            donde, clave = self._dato("direccion"), self._dato("clave")
        try:
            r = pedir(donde, "/sincronizar", cuerpo, clave)
        except YaNoVale:
            self.fallo = "Hay que conectarlo otra vez"
            self._visto = visto
            return []
        except SinConexion:
            self.fallo = "Tu ordenador no contesta"
            self._visto = visto  # se vuelve a probar con el siguiente cambio o al abrir la app
            return []
        self.fallo = ""
        with self.datos.escribir() as c:
            antes = c.total_changes
            self._poner(ultima=datetime.now().isoformat(timespec="minutes"))
            self._visto = visto + c.total_changes - antes
        return list(r.get("ordenes") or [])

    def hacer(self, encargos: list[dict]) -> None:
        """Aplica los encargos y se lo cuenta a quien mira la pantalla."""
        if self.app.actual not in TRANQUILAS:
            self._visto = -1  # al salir de esta pantalla se piden otra vez
            return
        hoy = self.app.hoy()
        nuevos, otros, mal = [], 0, 0
        for o in encargos:
            hecho = self._uno(o, hoy)
            if hecho is None:
                continue
            bien, mov = hecho
            if not bien:
                mal += 1
            elif mov is not None:
                nuevos.append(mov)
            else:
                otros += 1
        self.lanzar()  # el PC tiene que saber cómo ha ido
        if nuevos or otros:
            self.app.refrescar()
            self._contar(nuevos, otros)
        elif mal:
            aviso(self.app.page, "Tu agente pidió algo que no se pudo hacer.", tipo="info")

    def _uno(self, o: dict, hoy) -> tuple[bool, int | None] | None:
        """(ha ido bien, apunte nuevo). None si ya estaba hecho."""

        def de_orden(oid: str) -> int | None:
            f = self.datos.leer("SELECT mov FROM encargos WHERE id = ?", oid)
            return f[0][0] if f else None

        # El apunte y la marca de hecho entran juntos o no entra ninguno.
        with self.datos.escribir() as c:
            if self.datos.leer("SELECT 1 FROM encargos WHERE id = ?", o["id"]):
                return None
            try:
                mov = ordenes.aplicar(self.datos, o, hoy, de_orden)
            except ordenes.Rechazado as exc:
                c.execute("INSERT INTO encargos (id, error) VALUES (?, ?)", (o["id"], str(exc)))
                return False, None
            nuevo = mov if o["hacer"] == "apuntar" else None
            c.execute("INSERT INTO encargos (id, mov) VALUES (?, ?)", (o["id"], nuevo))
            return True, nuevo

    def _contar(self, nuevos: list[int], otros: int) -> None:
        def deshacer():
            with self.datos.escribir():
                for m in nuevos:
                    self.datos.borrar(m)
            self.app.refrescar()

        if nuevos and not otros:
            m = self.datos.movimiento(nuevos[0])
            que = euros(abs(m.cents), corto=True) if len(nuevos) == 1 else f"{len(nuevos)} cosas"
            aviso(self.app.page, f"Tu agente ha apuntado {que}.", deshacer=deshacer)
        else:
            n = len(nuevos) + otros
            aviso(self.app.page, f"Tu agente ha hecho {n} {'cambio' if n == 1 else 'cambios'}.")

    # ── Ajustes ──
    def fila(self) -> tuple:
        if not self.conectado:
            sub = "Conéctala con tu ordenador"
        elif self.fallo:
            sub = self.fallo
        elif u := self._dato("ultima"):
            d = datetime.fromisoformat(u)
            sub = f"Al día: {larga(d.date(), self.app.hoy()).lower()}, {d:%H:%M}"
        else:
            sub = "Conectada"
        return ft.Icons.SMART_TOY_ROUNDED, "Mi agente", sub, self._abrir

    def _abrir(self, _=None):
        if self.conectado and self.fallo != "Hay que conectarlo otra vez":
            self._ver()
        else:
            self._conectar()

    def _ver(self):
        dialogo(
            self.app.page,
            "Mi agente",
            texto(
                "Tu copia va a tu ordenador al abrir la app y cada vez que cambias algo. Lo que apunte tu agente sale "
                "marcado en Gastos.",
                color=C.tinta2,
            ),
            "Sincronizar",
            self.lanzar,
            borrar=self._soltar,
        )

    def _soltar(self):
        with self.datos.escribir() as c:
            c.execute("DELETE FROM conexion WHERE clave IN ('clave', 'ultima')")
        self.fallo = ""
        self.app.refrescar()
        aviso(self.app.page, "Desconectada de tu ordenador.")

    def _conectar(self):
        donde = campo("Dirección", self._dato("direccion"), hint_text="100.64.0.1:8797")
        donde.keyboard_type = ft.KeyboardType.URL
        donde.capitalization = None
        codigo = campo("Código", numero=True, max_length=9)

        def si():
            error_en(donde, None)
            error_en(codigo, None)
            if leer_direccion(donde.value) is None:
                error_en(donde, "Así: 100.64.0.1:8797")
                return False
            try:
                r = pedir(donde.value, "/emparejar", {"codigo": codigo.value or ""})
            except YaNoVale:
                codigo.value = ""
                error_en(codigo, "No vale o ha caducado. Pide otro.")
                return False
            except SinConexion:
                error_en(donde, "No contesta. ¿Está Tailscale activo?")
                return False
            self._poner(direccion=donde.value.strip(), clave=r["clave"])
            self.fallo = ""
            self.app.refrescar()
            self.lanzar()
            aviso(self.app.page, "Conectada.")

        cuerpo = ft.Column(
            [
                texto("En tu ordenador, «cashflet conectar» te da la dirección y el código.", color=C.tinta2),
                donde,
                codigo,
            ],
            spacing=12,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
        )
        dialogo(self.app.page, "Conectar", cuerpo, "Conectar", si)
