"""Copia de seguridad (JSON, se puede restaurar) y hoja de cálculo (CSV, solo para mirar)."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime

from datos import TABLAS, Datos
from idioma import di

FORMATO = 1


class CopiaMala(ValueError):
    """El archivo no es una copia de CashFlet que se pueda usar."""


def exportar(datos: Datos) -> bytes:
    cuerpo = {t: [dict(f) for f in datos.leer(f"SELECT * FROM {t}")] for t in TABLAS}
    return json.dumps(
        {"app": "cashflet", "formato": FORMATO, "hecha": datetime.now().isoformat(timespec="seconds"), **cuerpo},
        ensure_ascii=False,
        indent=1,
    ).encode("utf-8")


def abrir(crudo: bytes) -> dict:
    try:
        d = json.loads(crudo.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CopiaMala(di("Ese archivo no es una copia de CashFlet.")) from exc
    if not isinstance(d, dict) or d.get("app") != "cashflet":
        raise CopiaMala(di("Ese archivo no es una copia de CashFlet."))
    if not isinstance(d.get("formato"), int) or d["formato"] > FORMATO:
        raise CopiaMala(di("La copia es de una versión más nueva. Actualiza la app."))
    if any(not isinstance(d.get(t), list) for t in TABLAS):
        raise CopiaMala(di("A la copia le faltan datos."))
    return d


def restaurar(datos: Datos, d: dict) -> None:
    """Cambia todo lo que hay por lo de la copia. Si algo no cuadra, no se toca nada."""
    try:
        with datos.escribir() as c:
            for t in reversed(TABLAS):
                c.execute(f"DELETE FROM {t}")
            for t in TABLAS:
                buenas = {f["name"] for f in c.execute(f"PRAGMA table_info({t})")}
                for fila in d[t]:
                    cols = [k for k in fila if k in buenas]
                    c.execute(
                        f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                        [fila[k] for k in cols],
                    )
            # Una fecha rota no la rechaza SQLite, pero dejaría la app sin poder abrir.
            datos.movimientos()
            datos.fijos()
    except CopiaMala:
        raise
    except Exception as exc:
        raise CopiaMala(di("La copia está dañada. No se ha cambiado nada.")) from exc


def _celda(t: str) -> str:
    """Una nota que empieza por = la ejecutaría la hoja de cálculo: se le pone una comilla delante."""
    return "'" + t if t[:1] in ("=", "+", "-", "@", "\t", "\r") else t


def hoja(datos: Datos) -> bytes:
    """CSV con punto y coma y coma decimal, como lo abre una hoja de cálculo en español."""
    cats = {c.id: c.nombre for c in datos.categorias(archivadas=True)}
    metas = {m.id: m.nombre for m in datos.metas()}
    sal = io.StringIO()
    w = csv.writer(sal, delimiter=";", lineterminator="\r\n")
    w.writerow([di("Fecha"), di("Tipo"), di("Categoría"), di("Cantidad"), di("Nota")])
    for m in reversed(datos.movimientos()):
        signo = "-" if (m.tipo == "gasto") != (m.cents < 0) else ""
        quien = cats.get(m.categoria_id) or metas.get(m.meta_id) or ""
        w.writerow(
            [
                m.fecha.isoformat(),
                di(m.tipo.capitalize()),
                _celda(quien),
                f"{signo}{abs(m.cents) // 100},{abs(m.cents) % 100:02d}",
                _celda(m.nota),
            ]
        )
    return b"\xef\xbb\xbf" + sal.getvalue().encode("utf-8")
