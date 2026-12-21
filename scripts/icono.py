"""Dibuja `assets/icon.png` y su versión para Android: el bote sobre el verde de la casa."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from imagen import _bote  # noqa: E402

VERDE = "#0B7A3E"


def icono(alto: int, fondo: str | None) -> Image.Image:
    im = Image.new("RGBA", (1024, 1024), fondo or (0, 0, 0, 0))
    b = _bote(0.62, "bien", alto)
    im.alpha_composite(b, ((1024 - b.width) // 2, (1024 - b.height) // 2 - 10))
    return im


if __name__ == "__main__":
    a = RAIZ / "assets"
    icono(760, VERDE).convert("RGB").save(a / "icon.png", optimize=True)
    # Android recorta el icono adaptable: el dibujo va más pequeño, dentro de la zona segura.
    icono(560, None).save(a / "icon_android.png", optimize=True)
    icono(620, None).save(a / "splash.png", optimize=True)
