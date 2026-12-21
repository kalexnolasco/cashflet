"""Lo que guarda el servicio: la última copia del móvil, los encargos y lo ya avisado. Todo en una carpeta privada."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import uuid
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import copia  # noqa: E402
import ordenes  # noqa: E402
from datos import Datos  # noqa: E402

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ordenes (
    n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, cuerpo TEXT NOT NULL, creada REAL NOT NULL,
    resultado TEXT);
CREATE TABLE IF NOT EXISTS avisos (clave TEXT PRIMARY KEY, cuando REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
"""
CODIGO_DURA = 600
DIAS_DE_COPIAS = 60


class SinDatos(LookupError):
    """El móvil todavía no ha mandado nada."""


def carpeta() -> Path:
    base = os.environ.get("CASHFLET_AGENTE") or Path.home() / ".local/share/cashflet-agente"
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    p.chmod(0o700)
    return p


def _privado(ruta: Path, crudo: bytes) -> None:
    """Escribe entero o nada, y solo para su dueño."""
    tmp = ruta.with_name(f"{ruta.name}.{uuid.uuid4().hex}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(crudo)
    tmp.replace(ruta)


def _hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


class Almacen:
    def __init__(self, donde: Path | None = None, ahora=time.time):
        self.donde, self.ahora = donde or carpeta(), ahora
        self.cerrojo = threading.RLock()
        self._con = sqlite3.connect(self.donde / "servicio.db", check_same_thread=False, isolation_level=None)
        (self.donde / "servicio.db").chmod(0o600)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(ESQUEMA)

    def cerrar(self) -> None:
        self._con.close()

    def _ajuste(self, clave: str, defecto: str = "") -> str:
        f = self._con.execute("SELECT valor FROM ajustes WHERE clave = ?", (clave,)).fetchone()
        return f[0] if f else defecto

    def _ajustar(self, clave: str, valor) -> None:
        self._con.execute("INSERT OR REPLACE INTO ajustes VALUES (?, ?)", (clave, str(valor)))

    # ── claves ──
    def clave_agente(self) -> str:
        """La del agente vive en un archivo privado: la consola y la skill la leen de ahí."""
        ruta = self.donde / "clave-agente"
        if not ruta.exists():
            _privado(ruta, secrets.token_urlsafe(32).encode())
        return ruta.read_text().strip()

    def es_agente(self, clave: str) -> bool:
        return hmac.compare_digest(clave.encode(), self.clave_agente().encode())

    def es_movil(self, clave: str) -> bool:
        with self.cerrojo:
            buena = self._ajuste("movil")
        return bool(buena) and hmac.compare_digest(_hash(clave), buena)

    def nuevo_codigo(self) -> str:
        codigo = f"{secrets.randbelow(10**8):08d}"
        with self.cerrojo:
            self._ajustar("codigo", _hash(codigo))
            self._ajustar("codigo_hasta", self.ahora() + CODIGO_DURA)
            self._ajustar("codigo_fallos", 0)
        return codigo

    def emparejar(self, codigo: str) -> str | None:
        """Cambia un código bueno por la clave del móvil. A los cinco fallos, el código deja de valer."""
        with self.cerrojo:
            buena, fallos = self._ajuste("codigo"), int(self._ajuste("codigo_fallos", "0"))
            if not buena or fallos >= 5 or self.ahora() > float(self._ajuste("codigo_hasta", "0")):
                return None
            if not hmac.compare_digest(_hash(re.sub(r"\D", "", codigo)), buena):
                self._ajustar("codigo_fallos", fallos + 1)
                return None
            clave = secrets.token_urlsafe(32)
            self._ajustar("codigo", "")
            self._ajustar("movil", _hash(clave))
            return clave

    # ── el móvil ──
    def sincronizar(self, d: dict, hechas: dict[str, dict], marcas: dict[str, int]) -> list[dict]:
        """Guarda la copia del móvil y devuelve los encargos que le faltan.

        `hechas` es cómo fue cada encargo; `marcas`, qué apunte del móvil salió de cada uno.
        """
        crudo = json.dumps(d, ensure_ascii=False).encode()
        d = copia.abrir(crudo)
        prueba = Datos(":memory:")
        try:
            copia.restaurar(prueba, d)
        finally:
            prueba.cerrar()
        with self.cerrojo:
            actual, copias = self.donde / "copia.json", self.donde / "copias"
            copias.mkdir(mode=0o700, exist_ok=True)
            if actual.exists():
                antes = json.loads(actual.read_bytes())
                if len(d["movimientos"]) < len(antes["movimientos"]) / 2:  # móvil nuevo o vaciado: esa copia se aparta
                    _privado(copias / f"antes-{int(self.ahora())}.json", actual.read_bytes())
            _privado(actual, crudo)
            _privado(copias / f"{date.fromtimestamp(self.ahora()).isoformat()}.json", crudo)
            for vieja in sorted(copias.glob("[0-9]*.json"))[:-DIAS_DE_COPIAS]:
                vieja.unlink()
            for oid, res in hechas.items():
                self._con.execute(
                    "UPDATE ordenes SET resultado = ? WHERE id = ? AND resultado IS NULL", (json.dumps(res), oid)
                )
            self._ajustar("marcas", json.dumps(marcas))
            self._ajustar("sincronizado", self.ahora())
            return [json.loads(f["cuerpo"]) for f in self._pendientes()]

    def _pendientes(self) -> list[sqlite3.Row]:
        return self._con.execute("SELECT * FROM ordenes WHERE resultado IS NULL ORDER BY n").fetchall()

    @property
    def sincronizado(self) -> float | None:
        with self.cerrojo:
            v = self._ajuste("sincronizado")
        return float(v) if v else None

    # ── el agente ──
    def encargar(self, orden: dict, hoy: date) -> dict:
        """Prueba el encargo sobre la copia y lo deja en la bandeja. Repetir un id no lo encarga otra vez."""
        with self.cerrojo:
            f = self._con.execute("SELECT cuerpo FROM ordenes WHERE id = ?", (orden["id"],)).fetchone()
            if f:
                return json.loads(f[0])
            with self.vista(hoy) as v:
                ordenes.aplicar(v.datos, orden, hoy, v.apunte_de)
            self._con.execute(
                "INSERT INTO ordenes (id, cuerpo, creada) VALUES (?, ?, ?)",
                (orden["id"], json.dumps(orden, ensure_ascii=False), self.ahora()),
            )
            return orden

    def rechazadas(self, n: int = 10) -> list[dict]:
        with self.cerrojo:
            filas = self._con.execute("SELECT * FROM ordenes WHERE resultado IS NOT NULL ORDER BY n DESC LIMIT 200")
            malas = [(json.loads(f["cuerpo"]), json.loads(f["resultado"])) for f in filas]
        return [{"encargo": o, "motivo": r["error"]} for o, r in malas if r.get("error")][:n]

    @contextlib.contextmanager
    def vista(self, hoy: date):
        """Los datos del móvil con los encargos pendientes ya puestos, en memoria."""
        with self.cerrojo:
            ruta = self.donde / "copia.json"
            if not ruta.exists():
                raise SinDatos("El móvil aún no se ha sincronizado. Conéctalo en Ajustes, «Mi agente».")
            v = Vista(Datos(":memory:"))
            try:
                copia.restaurar(v.datos, copia.abrir(ruta.read_bytes()))
                v.datos.poner_al_dia(hoy)
                v.marcas = json.loads(self._ajuste("marcas", "{}"))
                for f in self._pendientes():
                    o = json.loads(f["cuerpo"])
                    try:
                        mid = ordenes.aplicar(v.datos, o, hoy, v.apunte_de)
                    except ordenes.Rechazado:
                        continue  # el móvil lo rechazará también, y ahí se sabrá
                    if o["hacer"] == "apuntar":
                        v.nuevas[o["id"]] = mid
                yield v
            finally:
                v.datos.cerrar()

    @property
    def cuantas_pendientes(self) -> int:
        with self.cerrojo:
            return len(self._pendientes())

    # ── avisos ──
    def avisado(self, clave: str) -> bool:
        with self.cerrojo:
            return self._con.execute("SELECT 1 FROM avisos WHERE clave = ?", (clave,)).fetchone() is not None

    def apuntar_avisos(self, claves: list[str]) -> None:
        with self.cerrojo:
            self._con.executemany("INSERT OR IGNORE INTO avisos VALUES (?, ?)", [(c, self.ahora()) for c in claves])


class Vista:
    def __init__(self, datos: Datos):
        self.datos = datos
        self.nuevas: dict[str, int] = {}  # encargo → apunte que aún no está en el móvil
        self.marcas: dict[str, int] = {}  # encargo → apunte del móvil

    def apunte_de(self, oid: str) -> int | None:
        return self.nuevas.get(oid, self.marcas.get(oid))

    def ref(self, mid: int) -> str:
        """Cómo se nombra un apunte hacia fuera: `m57` si está en el móvil, `o…` si aún no ha llegado."""
        return next((f"o{o}" for o, m in self.nuevas.items() if m == mid), f"m{mid}")
