"""Todo lo que guarda CashFlet: un SQLite dentro del móvil. Sin red, sin cuentas.

El dinero va en céntimos y las fechas en ISO. Cada operación es una transacción: si algo falla a medias, no queda nada a
medias.
"""

from __future__ import annotations

import contextlib
import os
import sqlite3
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from meses import Mes, dia_en, mes_de, mover

ESQUEMA = """
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, icono TEXT NOT NULL,
    orden INTEGER NOT NULL DEFAULT 0, archivada INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS topes (
    categoria_id INTEGER NOT NULL REFERENCES categorias(id) ON DELETE CASCADE,
    desde TEXT NOT NULL, cents INTEGER, PRIMARY KEY (categoria_id, desde));
CREATE TABLE IF NOT EXISTS fijos (
    id INTEGER PRIMARY KEY, tipo TEXT NOT NULL CHECK (tipo IN ('gasto','ingreso')), nombre TEXT NOT NULL,
    cents INTEGER NOT NULL CHECK (cents > 0), dia INTEGER NOT NULL CHECK (dia BETWEEN 1 AND 31),
    categoria_id INTEGER REFERENCES categorias(id), desde TEXT NOT NULL,
    cada INTEGER NOT NULL DEFAULT 1, fase INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS metas (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, icono TEXT NOT NULL,
    objetivo INTEGER NOT NULL CHECK (objetivo > 0), mensual INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY, tipo TEXT NOT NULL CHECK (tipo IN ('gasto','ingreso','ahorro')),
    fecha TEXT NOT NULL, cents INTEGER NOT NULL, categoria_id INTEGER REFERENCES categorias(id),
    meta_id INTEGER REFERENCES metas(id) ON DELETE CASCADE, fijo_id INTEGER, nota TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS mov_fecha ON movimientos (fecha);
CREATE TABLE IF NOT EXISTS aplicados (
    fijo_id INTEGER NOT NULL REFERENCES fijos(id) ON DELETE CASCADE, fecha TEXT NOT NULL,
    PRIMARY KEY (fijo_id, fecha));
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
"""

#: En el orden en que se pueden borrar y volver a llenar sin romper referencias.
TABLAS = ("categorias", "topes", "fijos", "metas", "movimientos", "aplicados", "ajustes")


@dataclass(frozen=True)
class Categoria:
    id: int
    nombre: str
    icono: str
    archivada: bool = False


@dataclass(frozen=True)
class Fijo:
    id: int
    tipo: str
    nombre: str
    cents: int
    dia: int
    categoria_id: int | None
    desde: date
    cada: int = 1  # meses entre uno y otro: 1, 2, 3, 6 o 12
    fase: int = 0  # en qué meses toca, si no son todos

    def toca(self, anio: int, mes: int) -> bool:
        return (anio * 12 + mes - 1 - self.fase) % self.cada == 0


@dataclass(frozen=True)
class Meta:
    id: int
    nombre: str
    icono: str
    objetivo: int
    mensual: int
    guardado: int = 0

    @property
    def falta(self) -> int:
        return max(0, self.objetivo - self.guardado)


@dataclass(frozen=True)
class Movimiento:
    id: int
    tipo: str
    fecha: date
    cents: int
    categoria_id: int | None = None
    meta_id: int | None = None
    fijo_id: int | None = None
    nota: str = ""


def ruta() -> Path:
    """El almacén privado de la app en Android; en el PC, la carpeta actual."""
    return Path(os.environ.get("FLET_APP_STORAGE_DATA") or os.getcwd()) / "cashflet.db"


class Datos:
    def __init__(self, donde: str | Path | None = None):
        # Flet atiende los toques en varios hilos: una conexión y un cerrojo.
        self._cerrojo = threading.RLock()
        self._con = sqlite3.connect(str(donde or ruta()), check_same_thread=False, isolation_level=None)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA foreign_keys = ON")
        self._con.executescript(ESQUEMA)
        # Las bases de la 1.0.0 no tienen estas dos columnas.
        hay = {f["name"] for f in self._con.execute("PRAGMA table_info(fijos)")}
        for col, defecto in (("cada", 1), ("fase", 0)):
            if col not in hay:
                self._con.execute(f"ALTER TABLE fijos ADD COLUMN {col} INTEGER NOT NULL DEFAULT {defecto}")

    @contextlib.contextmanager
    def escribir(self) -> Iterator[sqlite3.Connection]:
        """Todo o nada. Se puede anidar: solo confirma la de fuera."""
        with self._cerrojo:
            if self._con.in_transaction:
                yield self._con
                return
            self._con.execute("BEGIN IMMEDIATE")
            try:
                yield self._con
            except BaseException:
                self._con.execute("ROLLBACK")
                raise
            self._con.execute("COMMIT")

    def leer(self, sql: str, *args) -> list[sqlite3.Row]:
        with self._cerrojo:
            return self._con.execute(sql, args).fetchall()

    def cerrar(self) -> None:
        with self._cerrojo:
            self._con.close()

    # ── ajustes ──
    def ajuste(self, clave: str, defecto: str = "") -> str:
        f = self.leer("SELECT valor FROM ajustes WHERE clave = ?", clave)
        return f[0][0] if f else defecto

    def ajustar(self, clave: str, valor: str) -> None:
        with self.escribir() as c:
            c.execute("INSERT OR REPLACE INTO ajustes VALUES (?, ?)", (clave, str(valor)))

    @property
    def inicio(self) -> int:
        """El día en que empieza el mes."""
        try:
            return int(self.ajuste("inicio", "1"))
        except ValueError:
            return 1

    def mes(self, d: date) -> Mes:
        return mes_de(d, self.inicio)

    # ── categorías ──
    def categorias(self, *, archivadas: bool = False) -> list[Categoria]:
        filas = self.leer("SELECT * FROM categorias ORDER BY orden, id")
        return [
            Categoria(f["id"], f["nombre"], f["icono"], bool(f["archivada"]))
            for f in filas
            if archivadas or not f["archivada"]
        ]

    def categoria(self, cid: int | None) -> Categoria | None:
        return next((c for c in self.categorias(archivadas=True) if c.id == cid), None)

    def guardar_categoria(self, nombre: str, icono: str, tope: int | None, hoy: date, cid: int | None = None) -> int:
        with self.escribir() as c:
            if cid is None:
                orden = c.execute("SELECT COALESCE(MAX(orden), 0) + 1 FROM categorias").fetchone()[0]
                cid = c.execute(
                    "INSERT INTO categorias (nombre, icono, orden) VALUES (?, ?, ?)", (nombre, icono, orden)
                ).lastrowid
            else:
                c.execute("UPDATE categorias SET nombre = ?, icono = ? WHERE id = ?", (nombre, icono, cid))
            if self.topes(self.mes(hoy)).get(cid) != tope:
                # Cuenta desde este mes: los anteriores se siguen viendo con el tope que tenían.
                c.execute("DELETE FROM topes WHERE categoria_id = ? AND desde > ?", (cid, self.mes(hoy).clave))
                c.execute("INSERT OR REPLACE INTO topes VALUES (?, ?, ?)", (cid, self.mes(hoy).clave, tope))
        return cid

    def quitar_categoria(self, cid: int) -> None:
        """Con gastos se archiva (el historial la necesita); sin nada, se borra."""
        with self.escribir() as c:
            c.execute("DELETE FROM fijos WHERE categoria_id = ?", (cid,))
            if self.leer("SELECT 1 FROM movimientos WHERE categoria_id = ? LIMIT 1", cid):
                c.execute("UPDATE categorias SET archivada = 1 WHERE id = ?", (cid,))
            else:
                c.execute("DELETE FROM categorias WHERE id = ?", (cid,))

    def topes(self, mes: Mes) -> dict[int, int | None]:
        """El tope de cada categoría en ese mes: el último puesto hasta entonces o, antes del primero, el primero."""
        out: dict[int, int | None] = {}
        for f in self.leer("SELECT * FROM topes ORDER BY categoria_id, desde"):
            if f["categoria_id"] not in out or f["desde"] <= mes.fin.isoformat():
                out[f["categoria_id"]] = f["cents"]
        return out

    # ── movimientos ──
    @staticmethod
    def _mov(f: sqlite3.Row) -> Movimiento:
        return Movimiento(
            f["id"], f["tipo"], date.fromisoformat(f["fecha"]), f["cents"],
            f["categoria_id"], f["meta_id"], f["fijo_id"], f["nota"],
        )  # fmt: skip

    def movimientos(self, mes: Mes | None = None) -> list[Movimiento]:
        """Del más reciente al más antiguo."""
        if mes is None:
            filas = self.leer("SELECT * FROM movimientos ORDER BY fecha DESC, id DESC")
        else:
            filas = self.leer(
                "SELECT * FROM movimientos WHERE fecha BETWEEN ? AND ? ORDER BY fecha DESC, id DESC",
                mes.ini.isoformat(), mes.fin.isoformat(),
            )  # fmt: skip
        return [self._mov(f) for f in filas]

    def movimiento(self, mid: int) -> Movimiento | None:
        f = self.leer("SELECT * FROM movimientos WHERE id = ?", mid)
        return self._mov(f[0]) if f else None

    def apuntar(
        self,
        tipo: str,
        cents: int,
        fecha: date,
        *,
        categoria_id: int | None = None,
        meta_id: int | None = None,
        fijo_id: int | None = None,
        nota: str = "",
    ) -> int:
        # En negativo: una devolución de un gasto, o dinero que sale de una meta.
        if cents == 0 or (cents < 0 and tipo == "ingreso"):
            raise ValueError("La cantidad tiene que ser mayor que cero")
        with self.escribir() as c:
            return c.execute(
                "INSERT INTO movimientos (tipo, fecha, cents, categoria_id, meta_id, fijo_id, nota)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (tipo, fecha.isoformat(), cents, categoria_id, meta_id, fijo_id, nota.strip()),
            ).lastrowid

    def corregir(self, mid: int, cents: int, fecha: date, categoria_id: int | None, nota: str) -> None:
        if cents == 0:
            raise ValueError("La cantidad tiene que ser mayor que cero")
        with self.escribir() as c:
            c.execute(
                "UPDATE movimientos SET cents = ?, fecha = ?, categoria_id = ?, nota = ? WHERE id = ?",
                (cents, fecha.isoformat(), categoria_id, nota.strip(), mid),
            )

    def borrar(self, mid: int) -> None:
        with self.escribir() as c:
            c.execute("DELETE FROM movimientos WHERE id = ?", (mid,))

    # ── fijos ──
    def fijos(self) -> list[Fijo]:
        return [
            Fijo(
                f["id"],
                f["tipo"],
                f["nombre"],
                f["cents"],
                f["dia"],
                f["categoria_id"],
                date.fromisoformat(f["desde"]),
                max(1, f["cada"]),
                f["fase"],
            )  # fmt: skip
            for f in self.leer("SELECT * FROM fijos ORDER BY tipo DESC, dia, id")
        ]

    def guardar_fijo(
        self, tipo: str, nombre: str, cents: int, dia: int, categoria_id: int | None, hoy: date,
        fid: int | None = None, *, cada: int = 1, fase: int = 0,
    ) -> int:  # fmt: skip
        fase %= cada
        with self.escribir() as c:
            if fid is None:
                # Cuenta desde el principio de este mes: el alquiler del día 1 también es de este mes.
                fid = c.execute(
                    "INSERT INTO fijos (tipo, nombre, cents, dia, categoria_id, desde, cada, fase)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (tipo, nombre, cents, dia, categoria_id, self.mes(hoy).clave, cada, fase),
                ).lastrowid
            else:
                viejo = next(f for f in self.fijos() if f.id == fid)
                if (dia, cada, fase) != (viejo.dia, viejo.cada, viejo.fase):
                    self._mover_dia(c, viejo, dia, self.mes(hoy))
                c.execute(
                    "UPDATE fijos SET nombre = ?, cents = ?, dia = ?, categoria_id = ?, cada = ?, fase = ? WHERE id = ?",
                    (nombre, cents, dia, categoria_id, cada, fase, fid),
                )
        return fid

    def _mover_dia(self, c: sqlite3.Connection, f: Fijo, dia: int, mes: Mes) -> None:
        """Con las fechas nuevas no puede cobrarse un mes pasado, ni este otra vez si ya se cobró."""
        dados = []
        anio, m = f.desde.year, f.desde.month
        while (d := dia_en(anio, m, dia)) < mes.ini:
            dados.append(d)
            anio, m = mover(anio, m, 1)
        if self.leer(
            "SELECT 1 FROM aplicados WHERE fijo_id = ? AND fecha BETWEEN ? AND ?",
            f.id, mes.ini.isoformat(), mes.fin.isoformat(),
        ):  # fmt: skip
            dados.append(ocurre(dia, mes))
        c.executemany("INSERT OR IGNORE INTO aplicados VALUES (?, ?)", [(f.id, d.isoformat()) for d in dados])

    def quitar_fijo(self, fid: int) -> None:
        """Lo ya apuntado se queda; solo deja de repetirse."""
        with self.escribir() as c:
            c.execute("DELETE FROM fijos WHERE id = ?", (fid,))

    def poner_al_dia(self, hoy: date) -> int:
        """Apunta los fijos cuyo día ya llegó. Cada uno una sola vez por mes, aunque luego se borre o se corrija."""
        n = 0
        with self.escribir() as c:
            self._deshacer_futuro(c, hoy)
            for f in self.fijos():
                anio, mes = f.desde.year, f.desde.month
                while (d := dia_en(anio, mes, f.dia)) <= hoy:
                    if (
                        d >= f.desde
                        and f.toca(anio, mes)
                        and c.execute("INSERT OR IGNORE INTO aplicados VALUES (?, ?)", (f.id, d.isoformat())).rowcount
                    ):
                        self.apuntar(f.tipo, f.cents, d, categoria_id=f.categoria_id, fijo_id=f.id, nota=f.nombre)
                        n += 1
                    anio, mes = mover(anio, mes, 1)
        return n

    def _deshacer_futuro(self, c: sqlite3.Connection, hoy: date) -> None:
        """Si el móvil tuvo la fecha adelantada, los fijos de ese futuro se quitan: ya llegarán en su día.

        Un día de margen, por los viajes con cambio de hora.
        """
        limite = (hoy + timedelta(days=1)).isoformat()
        for f in self.leer(
            "SELECT id, fijo_id, fecha FROM movimientos WHERE fijo_id IS NOT NULL AND fecha > ?", limite
        ):
            c.execute("DELETE FROM movimientos WHERE id = ?", (f["id"],))
            c.execute("DELETE FROM aplicados WHERE fijo_id = ? AND fecha = ?", (f["fijo_id"], f["fecha"]))

    def pendientes(self, mes: Mes) -> list[tuple[date, Fijo]]:
        """Los fijos que aún no han llegado en ese mes, por fecha."""
        hechos = {(f["fijo_id"], f["fecha"]) for f in self.leer("SELECT * FROM aplicados")}
        out = []
        for f in self.fijos():
            d = ocurre(f.dia, mes)
            if d >= f.desde and f.toca(d.year, d.month) and (f.id, d.isoformat()) not in hechos:
                out.append((d, f))
        return sorted(out, key=lambda x: (x[0], x[1].id))

    # ── metas ──
    def metas(self) -> list[Meta]:
        return [
            Meta(f["id"], f["nombre"], f["icono"], f["objetivo"], f["mensual"], f["g"])
            for f in self.leer(
                "SELECT m.*, (SELECT COALESCE(SUM(cents), 0) FROM movimientos WHERE meta_id = m.id) AS g"
                " FROM metas m ORDER BY m.id"
            )
        ]

    def guardar_meta(self, nombre: str, icono: str, objetivo: int, mensual: int, mid: int | None = None) -> int:
        with self.escribir() as c:
            if mid is None:
                return c.execute(
                    "INSERT INTO metas (nombre, icono, objetivo, mensual) VALUES (?, ?, ?, ?)",
                    (nombre, icono, objetivo, mensual),
                ).lastrowid
            c.execute(
                "UPDATE metas SET nombre = ?, icono = ?, objetivo = ?, mensual = ? WHERE id = ?",
                (nombre, icono, objetivo, mensual, mid),
            )
            return mid

    def quitar_meta(self, mid: int) -> None:
        """Su dinero vuelve a estar disponible: se van también sus aportaciones."""
        with self.escribir() as c:
            c.execute("DELETE FROM metas WHERE id = ?", (mid,))


def ocurre(dia: int, mes: Mes) -> date:
    """La fecha de ese día del calendario dentro del mes de cada uno. Siempre hay exactamente una."""
    for d in (dia_en(mes.ini.year, mes.ini.month, dia), dia_en(mes.fin.year, mes.fin.month, dia)):
        if mes.contiene(d):
            return d
    raise AssertionError((dia, mes))  # imposible con inicio ≤ 28: lo recorren los tests
