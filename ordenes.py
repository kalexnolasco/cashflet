"""Los encargos de un agente: apuntar, corregir y borrar. Los aplican igual el móvil y el servicio del PC.

Un encargo nombra categorías y metas por su nombre y, si toca un apunte que ya existe, dice cómo era. Si en el móvil ya no
es así, se rechaza: más vale no hacer nada que corregir otro apunte.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from datetime import date

from datos import Datos, Movimiento
from dinero import MAXIMO

TIPOS = ("gasto", "devolucion", "ingreso", "ahorro", "sacar")


class Rechazado(ValueError):
    """El encargo no se puede hacer; el mensaje dice por qué."""


def llano(t: str) -> str:
    """«  Comer Fuéra » → «comer fuera»."""
    t = unicodedata.normalize("NFD", " ".join(str(t).split()).casefold())
    return "".join(c for c in t if not unicodedata.combining(c))


def por_nombre(cosas: list, nombre: str, que: str):
    hallado = next((c for c in cosas if llano(c.nombre) == llano(nombre)), None)
    if hallado is None:
        hay = ", ".join(c.nombre for c in cosas) or "ninguna"
        raise Rechazado(f"No existe la {que} «{nombre}». Hay: {hay}.")
    return hallado


def huella(m: Movimiento) -> dict:
    """Lo que tiene que seguir igual para poder tocar un apunte."""
    return {"tipo": m.tipo, "fecha": m.fecha.isoformat(), "cents": m.cents, "nota": m.nota}


def _cents(o: dict) -> int:
    c = o.get("cents")
    if not isinstance(c, int) or isinstance(c, bool) or not 0 < c <= MAXIMO:
        raise Rechazado("La cantidad tiene que ser mayor que cero.")
    return c


def _fecha(o: dict, hoy: date) -> date:
    try:
        f = date.fromisoformat(o["fecha"])
    except (KeyError, TypeError, ValueError) as exc:
        raise Rechazado("La fecha va así: 2026-12-21.") from exc
    if f > hoy:
        raise Rechazado("Esa fecha aún no ha llegado.")
    return f


def _apuntar(datos: Datos, o: dict, hoy: date) -> int:
    tipo, cents, fecha, nota = o.get("tipo"), _cents(o), _fecha(o, hoy), str(o.get("nota") or "")[:80]
    if tipo in ("gasto", "devolucion"):
        c = por_nombre(datos.categorias(), o.get("categoria") or "", "categoría")
        return datos.apuntar("gasto", cents if tipo == "gasto" else -cents, fecha, categoria_id=c.id, nota=nota)
    if tipo == "ingreso":
        return datos.apuntar("ingreso", cents, fecha, nota=nota)
    if tipo in ("ahorro", "sacar"):
        m = por_nombre(datos.metas(), o.get("meta") or "", "meta")
        if tipo == "sacar" and cents > m.guardado:
            raise Rechazado(f"En «{m.nombre}» no hay tanto guardado.")
        return datos.apuntar("ahorro", cents if tipo == "ahorro" else -cents, fecha, meta_id=m.id, nota=nota)
    raise Rechazado(f"No sé qué es «{tipo}». Vale: {', '.join(TIPOS)}.")


def _corregir(datos: Datos, m: Movimiento, o: dict, hoy: date) -> None:
    if m.tipo == "ahorro":
        raise Rechazado("Lo de una meta no se corrige: se borra y se apunta otra vez.")
    cents = _cents(o) if "cents" in o else abs(m.cents)
    cat = m.categoria_id
    if o.get("categoria"):
        if m.tipo != "gasto":
            raise Rechazado("Un ingreso no lleva categoría.")
        cat = por_nombre(datos.categorias(), o["categoria"], "categoría").id
    datos.corregir(
        m.id,
        -cents if m.cents < 0 else cents,
        _fecha(o, hoy) if "fecha" in o else m.fecha,
        cat,
        str(o["nota"] or "")[:80] if "nota" in o else m.nota,
    )


def aplicar(datos: Datos, o: dict, hoy: date, de_orden: Callable[[str], int | None]) -> int:
    """Hace un encargo y devuelve el id del apunte. `de_orden` dice qué apunte salió de otro encargo."""
    hacer = o.get("hacer")
    if hacer == "apuntar":
        return _apuntar(datos, o, hoy)
    if hacer not in ("corregir", "borrar"):
        raise Rechazado("Encargo desconocido: actualiza la app.")
    mid = o["mov"] if o.get("mov") is not None else de_orden(o.get("orden") or "")
    m = datos.movimiento(mid) if mid is not None else None
    if m is None or huella(m) != o.get("antes"):
        raise Rechazado("Ese apunte ha cambiado en el móvil. Míralo otra vez.")
    if hacer == "borrar":
        datos.borrar(m.id)
    else:
        _corregir(datos, m, o, hoy)
    return m.id
