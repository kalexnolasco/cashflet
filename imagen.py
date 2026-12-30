"""La imagen del cierre de mes: un PNG vertical para compartir, con cantidades o sin ellas."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from cuentas import BIEN, CERCA, PASADO, Resumen
from dinero import euros
from idioma import di
from textos_cierre import dicho, filas
from theme import C

FUENTES = Path(__file__).parent / "assets" / "fonts"
ANCHO, ALTO, MARGEN = 1080, 1350, 72
_COLOR = {BIEN: C.verde, CERCA: C.amarillo, PASADO: C.rojo}
_LIQUIDO = {BIEN: "#3DBE74", CERCA: C.amarillo, PASADO: "#E5674F"}


def _letra(nombre: str, tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FUENTES / nombre), tam)


def _caber(d: ImageDraw.ImageDraw, t: str, letra, ancho: float) -> str:
    if d.textlength(t, letra) <= ancho:
        return t
    while t and d.textlength(t + "…", letra) > ancho:
        t = t[:-1]
    return t.rstrip() + "…"


def _bote(lleno: float, estado: str, alto: int) -> Image.Image:
    """El mismo bote de `bote.py`, dibujado con Pillow (que no lee SVG), al doble y reducido."""
    k = alto * 2 / 140
    im = Image.new("RGBA", (round(120 * k), alto * 2))
    d = ImageDraw.Draw(im)

    def caja(x, y, w, h):
        return (x * k, y * k, (x + w) * k, (y + h) * k)

    g = round(4 * k)
    d.rounded_rectangle(caja(14, 32, 92, 100), 22 * k, fill=C.blanco)
    if lleno:
        y = 128 - 90 * (0.06 + 0.88 * max(0.0, min(1.0, lleno)))
        mascara = Image.new("L", im.size)
        ImageDraw.Draw(mascara).rounded_rectangle(caja(16, 34, 88, 96), 20 * k, fill=255)
        capa = Image.new("RGBA", im.size)
        dc = ImageDraw.Draw(capa)
        if y <= 79:  # más abajo taparían la cara
            for x, dy in ((38, 1), (60, -3), (82, 2)):
                dc.ellipse(caja(x - 9, y + dy - 9, 18, 18), fill=C.amarillo, outline=C.tinta, width=round(3 * k))
        dc.rectangle(caja(10, y, 100, 140), fill=_LIQUIDO[estado])
        dc.line((10 * k, y * k, 110 * k, y * k), fill=C.tinta, width=round(3 * k))
        im.paste(capa, mask=Image.composite(capa.getchannel("A"), Image.new("L", im.size), mascara))
    d.rounded_rectangle(caja(14, 32, 92, 100), 22 * k, outline=C.tinta, width=g)
    d.rounded_rectangle(caja(22, 10, 76, 24), 8 * k, fill="#D9A066", outline=C.tinta, width=g)
    d.rounded_rectangle(caja(46, 19, 28, 5), 2.5 * k, fill=C.tinta)
    for x in (46, 74):
        d.ellipse(caja(x - 5, 79, 10, 10), fill=C.tinta)
    if estado == BIEN:
        d.arc(caja(46, 86, 28, 18), 20, 160, fill=C.tinta, width=g)
    elif estado == PASADO:
        d.arc(caja(46, 97, 28, 18), 200, 340, fill=C.tinta, width=g)
    else:
        d.line((49 * k, 100 * k, 71 * k, 100 * k), fill=C.tinta, width=g)
    return im.resize((im.width // 2, alto), Image.LANCZOS)


def cierre(r: Resumen, *, con_cantidades: bool = True) -> bytes:
    im = Image.new("RGB", (ANCHO, ALTO), C.hoja)
    d = ImageDraw.Draw(im)
    der = ANCHO - MARGEN
    grande, media, chica = (_letra("Bricolage-800.ttf", t) for t in (88, 42, 34))
    normal = _letra("Bricolage-500.ttf", 40)
    mono = _letra("MartianMono-700.ttf", 32)

    alto_cab = 430
    d.rectangle((0, 0, ANCHO, alto_cab), fill=C.verde)
    d.line((0, alto_cab, ANCHO, alto_cab), fill=C.tinta, width=6)
    bote = _bote(r.lleno, r.estado, 330)
    im.paste(bote, (der - bote.width, 56), bote)
    libre = der - bote.width - MARGEN - 30
    d.text((MARGEN, 90), _caber(d, r.mes.nombre.capitalize(), grande, libre), font=grande, fill=C.blanco)
    d.text((MARGEN, 200), str(r.mes.anio), font=media, fill=C.amarillo)
    d.text((MARGEN, 282), _caber(d, dicho(r, con_cantidades), media, libre), font=media, fill=C.blanco)

    y = alto_cab + 50
    if con_cantidades:
        w = (der - MARGEN - 2 * 24) / 3
        for i, (nombre, cents) in enumerate(
            ((di("Entró"), r.ingresos), (di("Salió"), r.gastos), (di("Guardado"), r.ahorro))
        ):
            x = MARGEN + i * (w + 24)
            d.rounded_rectangle((x, y, x + w, y + 128), 22, fill=C.blanco, outline=C.tinta, width=5)
            d.text((x + 24, y + 18), nombre, font=chica, fill=C.tinta2)
            d.text((x + 24, y + 72), _caber(d, euros(cents, corto=True), mono, w - 40), font=mono, fill=C.tinta)
        y += 176

    # Las que caben; el resto, juntas en «Lo demás».
    lista = filas(r, caben=int((ALTO - 120 - y) // 100))
    for nombre, cents, parte, estado in lista:
        t = euros(cents) if con_cantidades else f"{parte * 100:.0f} %"
        ancho_t = d.textlength(t, mono)
        d.text((MARGEN, y), _caber(d, nombre, normal, der - MARGEN - ancho_t - 30), font=normal, fill=C.tinta)
        d.text((der - ancho_t, y + 8), t, font=mono, fill=C.tinta)
        yb = y + 56
        d.rounded_rectangle((MARGEN, yb, der, yb + 24), 12, fill=C.hundido)
        if parte:
            d.rounded_rectangle(
                (MARGEN, yb, max(MARGEN + 24, MARGEN + (der - MARGEN) * parte), yb + 24), 12, fill=_COLOR[estado]
            )
        d.rounded_rectangle((MARGEN, yb, der, yb + 24), 12, outline=C.tinta, width=4)
        y += 100

    pie = "cash.kalexnolasco.com"
    d.text(((ANCHO - d.textlength(pie, chica)) / 2, ALTO - 84), pie, font=chica, fill=C.verde)
    sal = io.BytesIO()
    im.save(sal, "PNG", optimize=True)
    return sal.getvalue()
