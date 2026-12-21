"""Lo que dice el cierre del mes: lo mismo en la pantalla y en la imagen."""

from __future__ import annotations

from cuentas import BIEN, Linea, Resumen
from dinero import euros


def dicho(r: Resumen, con_cantidades: bool) -> str:
    if con_cantidades:
        if r.entra <= 0:
            return f"Gastaste {euros(r.gastos, corto=True)}"
        if r.queda < 0:
            return f"{euros(-r.queda, corto=True)} de más"
        return f"{'Sobraron' if r.cerrado else 'Quedan'} {euros(r.queda, corto=True)}"
    con_tope = [x for x in r.lineas if x.tope is not None]
    if not con_tope:
        return "Así se repartió"
    dentro = sum(x.gastado <= x.tope for x in con_tope)
    return "Todo dentro del tope" if dentro == len(con_tope) else f"{dentro} de {len(con_tope)} dentro del tope"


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
        out = [*out[: caben - 1], ("Lo demás", resto, resto / total, BIEN)]
    return out
