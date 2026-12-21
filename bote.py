"""El bote: el dibujo de CashFlet. Se vacía según gastas y pone cara de cómo vas.

SVG propio, el mismo en la app y en la web (`web/generar.py`).
"""

from __future__ import annotations

import base64

TINTA, VERDE, CLARO, AMARILLO, ROJO, CORCHO = "#0B0F0C", "#0B7A3E", "#3DBE74", "#F7C948", "#E5674F", "#D9A066"
#: El interior del bote, en el lienzo de 120 × 140.
_ARRIBA, _ABAJO = 38, 128

_CARAS = {
    "bien": '<path d="M48 97q12 11 24 0" fill="none"/>',
    "cerca": '<path d="M49 100h22" fill="none"/>',
    "pasado": '<path d="M48 104q12 -11 24 0" fill="none"/>',
}


def bote(lleno: float, estado: str = "bien", *, monedas: bool = True) -> str:
    """El SVG con el bote lleno de 0 a 1."""
    lleno = max(0.0, min(1.0, lleno))
    y = _ABAJO - (_ABAJO - _ARRIBA) * (0.06 + 0.88 * lleno if lleno else 0)
    liquido = {"bien": CLARO, "cerca": AMARILLO, "pasado": ROJO}[estado]
    monedas_svg = ""
    if monedas and y <= 79:
        # Unas monedas asomando por encima del nivel, mientras no tapen la cara.
        monedas_svg = "".join(
            f'<circle cx="{x}" cy="{y + dy:.1f}" r="9" fill="{AMARILLO}"/><path d="M{x} {y + dy - 4:.1f}v8"/>'
            for x, dy in ((38, 1), (60, -3), (82, 2))
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 140">
<defs><clipPath id="dentro"><rect x="16" y="34" width="88" height="96" rx="20"/></clipPath></defs>
<g stroke="{TINTA}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
<rect x="16" y="34" width="88" height="96" rx="20" fill="#FFFFFF"/>
<g clip-path="url(#dentro)" stroke-width="3">{monedas_svg}<rect x="10" y="{y:.1f}" width="100" height="{140 - y:.1f}" fill="{liquido}" stroke="none"/><path d="M10 {y:.1f}h100"/></g>
<rect x="16" y="34" width="88" height="96" rx="20" fill="none"/>
<rect x="24" y="12" width="72" height="20" rx="6" fill="{CORCHO}"/>
<rect x="46" y="19" width="28" height="5" rx="2.5" fill="{TINTA}" stroke="none"/>
<circle cx="46" cy="84" r="5" fill="{TINTA}" stroke="none"/><circle cx="74" cy="84" r="5" fill="{TINTA}" stroke="none"/>
{_CARAS[estado]}
</g></svg>"""


def en_base64(lleno: float, estado: str = "bien") -> str:
    return base64.b64encode(bote(lleno, estado).encode()).decode()
