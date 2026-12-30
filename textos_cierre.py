"""Lo que dice el cierre del mes: lo mismo en la pantalla y en la imagen."""

from __future__ import annotations

from cuentas import BIEN, Linea, Resumen
from dinero import euros
from idioma import di


def dicho(r: Resumen, con_cantidades: bool) -> str:
    if con_cantidades:
        if r.entra <= 0:
            return di("Gastaste {x}", x=euros(r.gastos, corto=True))
        if r.queda < 0:
            return di("{x} de más", x=euros(-r.queda, corto=True))
        return di("Sobraron {x}" if r.cerrado else "Quedan {x}", x=euros(r.queda, corto=True))
    con_tope = [x for x in r.lineas if x.tope is not None]
    if not con_tope:
        return di("Así se repartió")
    dentro = sum(x.gastado <= x.tope for x in con_tope)
    return (
        di("Todo dentro del tope")
        if dentro == len(con_tope)
        else di("{a} de {b} dentro del tope", a=dentro, b=len(con_tope))
    )


def gastadas(r: Resumen) -> list[Linea]:
    """Las categorías con gasto, de más a menos. Donde te devolvieron más de lo gastado, no hay nada que repartir."""
    return sorted((x for x in r.lineas if x.gastado > 0), key=lambda x: -x.gastado)


def filas(r: Resumen, caben: int | None = None) -> list[tuple[str, int, float, str]]:
    """(nombre, céntimos, parte del total, estado), de más a menos. Si no caben, el resto va junto."""
    lineas = gastadas(r)
    total = sum(x.gastado for x in lineas)
    out = [(x.categoria.nombre, x.gastado, x.gastado / total, x.estado) for x in lineas]
    if caben and len(out) > caben:
        resto = sum(f[1] for f in out[caben - 1 :])
        out = [*out[: caben - 1], (di("Lo demás"), resto, resto / total, BIEN)]
    return out
