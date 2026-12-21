#!/usr/bin/env python3
"""El servicio de CashFlet para agentes. Solo la librería estándar.

    python3 agente/servidor.py            escucha en 127.0.0.1 y en la dirección de Tailscale

La configuración, si hace falta, en `config.json` de la carpeta de datos:
    {"puerto": 8797, "direcciones": ["127.0.0.1", "100.x.y.z"], "avisar": ["programa", "que", "lee", "el", "texto"]}
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import informes
from almacen import Almacen, SinDatos, carpeta  # pone la raíz del repo en sys.path

import ordenes
from copia import CopiaMala
from dinero import leer
from meses import corta

PUERTO = 8797
MAXIMO_CUERPO = 20_000_000
GUIA = Path(__file__).with_name("llms.txt")


class Fallo(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


def configuracion(donde: Path) -> dict:
    ruta = donde / "config.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def direccion_tailscale() -> str | None:
    try:
        sal = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=5).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return sal[0] if sal else None


def a_cents(v) -> int:
    """12.5, "12,50" o "1.620,50" → céntimos."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise Fallo(400, '`euros` va así: 12.5 o "12,50".')
    if isinstance(v, str):
        c = leer(v)
    else:
        try:
            exacto = Decimal(str(v)) * 100
            c = int(exacto) if exacto == int(exacto) else None
        except (InvalidOperation, OverflowError, ValueError):
            c = None
    if not c or c < 0:
        raise Fallo(400, "`euros` tiene que ser mayor que cero y con dos decimales como mucho.")
    return c


def a_fecha(v, hoy: date) -> str:
    if v in (None, "", "hoy"):
        return hoy.isoformat()
    if v == "ayer":
        return (hoy - timedelta(days=1)).isoformat()
    return str(v)


class Servicio:
    def __init__(self, almacen: Almacen, hoy=date.today):
        self.almacen, self.hoy = almacen, hoy

    # ── móvil ──
    def emparejar(self, cuerpo: dict) -> dict:
        clave = self.almacen.emparejar(str(cuerpo.get("codigo", "")))
        if clave is None:
            raise Fallo(403, "Ese código no vale o ha caducado.")
        return {"clave": clave}

    def sincronizar(self, cuerpo: dict) -> dict:
        hechas, marcas = cuerpo.get("hechas"), cuerpo.get("marcas")
        if not isinstance(hechas, dict) or not isinstance(marcas, dict):
            raise Fallo(400, "Faltan datos.")
        return {"ordenes": self.almacen.sincronizar(cuerpo.get("copia"), hechas, marcas)}

    # ── agente: leer ──
    def estado(self, _q) -> dict:
        t = self.almacen.sincronizado
        return {
            "ultima_vez_del_movil": datetime.fromtimestamp(t).isoformat(timespec="minutes") if t else None,
            "encargos_que_faltan_por_llegar_al_movil": self.almacen.cuantas_pendientes,
            "encargos_rechazados": self.almacen.rechazadas(),
        }

    def leer(self, que: str, q: dict):
        hoy = self.hoy()
        with self.almacen.vista(hoy) as v:
            d = v.datos
            if que == "categorias":
                topes = d.topes(d.mes(hoy))
                return [
                    {"nombre": c.nombre, "tope": None if topes.get(c.id) is None else informes.dinero(topes[c.id])}
                    for c in d.categorias()
                ]
            todo = que == "movimientos" and q.get("mes") == "todos"
            try:
                mes = informes.mes_pedido(v, None if todo else q.get("mes"), hoy)
            except ValueError as exc:
                raise Fallo(400, str(exc)) from exc
            if que == "resumen":
                return informes.resumen(v, mes, hoy)
            if que == "informe":
                return informes.informe(v, mes, hoy)
            movs = d.movimientos(None if todo else mes)
            todos = informes.apuntes(v, movs)
            if q.get("categoria"):
                todos = [m for m in todos if ordenes.llano(m.get("categoria", "")) == ordenes.llano(q["categoria"])]
            if q.get("texto"):
                todos = [m for m in todos if ordenes.llano(q["texto"]) in ordenes.llano(m["nota"])]
            total = sum(m["cents"] * (-1 if m["tipo"] == "devolucion" else 1) for m in todos
                        if m["tipo"] in ("gasto", "devolucion"))  # fmt: skip
            return {"cuantos": len(todos), "gastado": informes.dinero(total), "movimientos": todos[:500]}

    # ── agente: encargar ──
    def _encargar(self, orden: dict) -> dict:
        try:
            orden = self.almacen.encargar(orden, self.hoy())
        except ordenes.Rechazado as exc:
            raise Fallo(422, str(exc)) from exc
        return {
            "hecho": True,
            "id": f"o{orden['id']}" if orden["hacer"] == "apuntar" else None,
            "aviso": "Llegará al móvil la próxima vez que se abra CashFlet.",
        }

    def apuntar(self, c: dict) -> dict:
        orden = {
            # Con `clave`, repetir la misma petición no apunta dos veces.
            "id": hashlib.sha256(str(c["clave"]).encode()).hexdigest()[:32] if c.get("clave") else uuid.uuid4().hex,
            "hacer": "apuntar",
            "tipo": c.get("tipo", "gasto"),
            "cents": a_cents(c.get("euros")),
            "fecha": a_fecha(c.get("fecha"), self.hoy()),
            "nota": str(c.get("nota") or ""),
            **{k: str(c[k]) for k in ("categoria", "meta") if c.get(k)},
        }
        return self._encargar(orden)

    def _sobre(self, ref: str) -> dict:
        """El apunte del que se habla y cómo es ahora."""
        with self.almacen.vista(self.hoy()) as v:
            es_orden = ref.startswith("o")
            mid = v.apunte_de(ref[1:]) if es_orden else int(ref[1:])
            m = v.datos.movimiento(mid) if mid is not None else None
            if m is None:
                raise Fallo(404, "No existe ese apunte.")
            cual = {"orden": ref[1:]} if es_orden else {"mov": m.id}
            return {"id": uuid.uuid4().hex, **cual, "antes": ordenes.huella(m)}

    def corregir(self, ref: str, c: dict) -> dict:
        nuevo: dict = {}
        if "euros" in c:
            nuevo["cents"] = a_cents(c["euros"])
        if "fecha" in c:
            nuevo["fecha"] = a_fecha(c["fecha"], self.hoy())
        nuevo |= {k: str(c[k] or "") for k in ("nota", "categoria") if k in c}
        if not nuevo:
            raise Fallo(400, "Di qué cambia: euros, fecha, categoria o nota.")
        return self._encargar({**self._sobre(ref), "hacer": "corregir", **nuevo})

    def borrar(self, ref: str, q: dict) -> dict:
        if q.get("confirmado") != "si":
            raise Fallo(409, "Borrar no se puede deshacer. Pregunta antes y, con el sí, repite con ?confirmado=si")
        return self._encargar({**self._sobre(ref), "hacer": "borrar"})


REF = re.compile(r"/movimientos/(m\d{1,15}|o[0-9a-f]{32})")


class Puerta(BaseHTTPRequestHandler):
    servicio: Servicio
    server_version, sys_version = "cashflet", ""
    timeout = 30

    def log_message(self, *a):  # ni cantidades ni claves en el diario del sistema
        pass

    def _cuerpo(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError as exc:
            raise Fallo(400, "Petición mal hecha.") from exc
        if not 0 <= n <= MAXIMO_CUERPO:
            raise Fallo(413, "Demasiado grande.")
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, RecursionError) as exc:
            raise Fallo(400, "El cuerpo tiene que ser JSON.") from exc
        if not isinstance(d, dict):
            raise Fallo(400, "El cuerpo tiene que ser un objeto JSON.")
        return d

    def _atender(self):
        s, u = self.servicio, urlsplit(self.path)
        q = {k: v[-1] for k, v in parse_qs(u.query).items()}
        que, metodo = u.path.rstrip("/") or "/", self.command
        if metodo == "GET" and que in ("/", "/llms.txt"):
            return GUIA.read_text(encoding="utf-8")
        if (metodo, que) == ("POST", "/emparejar"):
            return s.emparejar(self._cuerpo())
        clave = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        if (metodo, que) == ("POST", "/sincronizar"):
            cuerpo = self._cuerpo()  # se lee antes de decir que no: si no, el móvil ve un corte y no un 401
            if not s.almacen.es_movil(clave):
                raise Fallo(401, "Este móvil ya no está conectado.")
            return s.sincronizar(cuerpo)
        if not s.almacen.es_agente(clave):
            raise Fallo(401, "Falta la clave del agente: Authorization: Bearer …")
        if metodo == "GET" and que == "/estado":
            return s.estado(q)
        if metodo == "GET" and que[1:] in ("resumen", "informe", "movimientos", "categorias"):
            return s.leer(que[1:], q)
        if (metodo, que) == ("POST", "/movimientos"):
            return s.apuntar(self._cuerpo())
        if ref := REF.fullmatch(que):
            if metodo == "PATCH":
                return s.corregir(ref[1], self._cuerpo())
            if metodo == "DELETE":
                return s.borrar(ref[1], q)
        raise Fallo(404, "No existe. La guía está en /llms.txt")

    def _contestar(self):
        try:
            codigo, d = 200, self._atender()
        except Fallo as exc:
            codigo, d = exc.codigo, {"error": str(exc)}
        except SinDatos as exc:
            codigo, d = 409, {"error": str(exc)}
        except CopiaMala as exc:
            codigo, d = 422, {"error": str(exc)}
        except Exception as exc:
            print(f"{self.command} falló: {type(exc).__name__}", file=sys.stderr, flush=True)
            codigo, d = 500, {"error": "Ha fallado el servicio."}
        texto = isinstance(d, str)
        crudo = (d if texto else json.dumps(d, ensure_ascii=False)).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", f"{'text/plain' if texto else 'application/json'}; charset=utf-8")
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(crudo)

    do_GET = do_POST = do_PATCH = do_DELETE = _contestar


# ── avisos ──


def mandar(orden: list[str], texto: str) -> bool:
    try:
        return subprocess.run(orden, input=texto, text=True, capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def repasar(almacen: Almacen, ahora: datetime, enviar) -> int:
    """Manda en un solo mensaje lo que toque y no se haya dicho ya. Solo de 9 a 22 h."""
    if not 9 <= ahora.hour < 22 or almacen.sincronizado is None:
        return 0
    hoy = ahora.date()
    with almacen.vista(hoy) as v:
        nuevos = [(c, t) for c, t in informes.avisos(v, hoy) if not almacen.avisado(c)]
    if not nuevos:
        return 0
    lineas = ["CashFlet"] + [t for _, t in nuevos]
    visto = date.fromtimestamp(almacen.sincronizado)
    if (hoy - visto).days > 1:
        lineas.append(f"Son datos del {corta(visto)}, la última vez que abriste la app.")
    if not enviar("\n\n".join(lineas)):
        return 0  # no se da por dicho: se prueba en la siguiente vuelta
    almacen.apuntar_avisos([c for c, _ in nuevos])
    return len(nuevos)


def vigilar(almacen: Almacen, orden: list[str], cada: int = 300):
    while True:
        try:
            repasar(almacen, datetime.now(), lambda t: mandar(orden, t))
        except Exception as exc:
            print(f"avisos: {type(exc).__name__}", file=sys.stderr, flush=True)
        time.sleep(cada)


def abrir(servicio: Servicio, direccion: str, puerto: int) -> ThreadingHTTPServer:
    puerta = type("PuertaDeEste", (Puerta,), {"servicio": servicio})
    s = ThreadingHTTPServer((direccion, puerto), puerta)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def main():
    donde = carpeta()
    conf = configuracion(donde)
    almacen = Almacen(donde)
    almacen.clave_agente()
    servicio, puerto = Servicio(almacen), conf.get("puerto", PUERTO)
    abrir(servicio, "127.0.0.1", puerto)
    print(f"en 127.0.0.1:{puerto}", flush=True)
    if conf.get("avisar"):
        threading.Thread(target=vigilar, args=(almacen, conf["avisar"]), daemon=True).start()
    # Tailscale puede tardar en levantarse al encender el PC, o cambiar de dirección.
    abiertas: dict[str, ThreadingHTTPServer] = {}
    while True:
        for d in conf.get("direcciones") or [direccion_tailscale()]:
            if d and d != "127.0.0.1" and d not in abiertas:
                try:
                    abiertas[d] = abrir(servicio, d, puerto)
                    print(f"en {d}:{puerto}", flush=True)
                except OSError:
                    pass
        time.sleep(30)


if __name__ == "__main__":
    main()
