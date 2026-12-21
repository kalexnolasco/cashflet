"""El dinero, siempre en céntimos enteros. Nunca `float`: 0,1 + 0,2 no da 0,3."""

from __future__ import annotations

import re

#: Un gasto por encima de esto es un dedo que se ha ido, no un gasto.
MAXIMO = 99_999_999


def leer(texto: str | None) -> int | None:
    """«1.620,5» → 162050. Vacío, basura o negativo → None.

    La coma manda en los decimales. Un punto solo es de miles si detrás van tres cifras: «1.620» son mil seiscientos
    veinte y «12.50», doce con cincuenta.
    """
    t = re.sub(r"[\s€]", "", texto or "")
    if not re.fullmatch(r"\d[\d.]*(,\d*)?|,\d+", t):
        return None
    if "," in t:
        entero, _, deci = t.partition(",")
        entero = entero.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        entero, deci = t.replace(".", ""), ""
    elif t.count(".") <= 1:
        entero, _, deci = t.partition(".")
    else:
        return None
    if len(deci) > 2:
        return None
    cents = int(entero or 0) * 100 + int((deci + "00")[:2])
    return cents if cents <= MAXIMO else None


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def euros(cents: int, *, corto: bool = False) -> str:
    """162050 → «1.620,50 €». Con `corto`, sin los decimales cuando son cero. El espacio no deja partir la línea."""
    signo = "−" if cents < 0 else ""
    entero, deci = divmod(abs(cents), 100)
    cola = "" if corto and deci == 0 else f",{deci:02d}"
    return f"{signo}{_miles(entero)}{cola}\u00a0€"


def editable(cents: int | None) -> str:
    """Lo que se pone en un campo para corregirlo: «1620,50», «45»."""
    if cents is None:
        return ""
    entero, deci = divmod(cents, 100)
    return f"{entero},{deci:02d}" if deci else str(entero)


# ── El teclado de «Apuntar» ──────────────────────────────────────────────────


def teclear(actual: str, tecla: str) -> str:
    """El texto que queda al pulsar una tecla: cifras, «,» o «⌫». Lo que no cabe, se ignora."""
    if tecla == "⌫":
        return actual[:-1]
    if tecla == ",":
        return actual if "," in actual else (actual or "0") + ","
    if "," in actual:
        return actual if len(actual.partition(",")[2]) >= 2 else actual + tecla
    if actual == "0":
        return tecla
    return actual if len(actual) >= 6 else actual + tecla
