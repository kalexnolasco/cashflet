"""El estilo de kalexnolasco: hoja y tinta, verde primero, amarillo para avisar. Un solo tema, claro.

Ninguna pantalla escribe un color: todo sale de `C`. `tests/test_pantallas.py` comprueba el contraste.
"""

from __future__ import annotations

import flet as ft


class C:
    hoja = "#F3F4F1"
    blanco = "#FFFFFF"
    hundido = "#E8EAE5"
    borde = "#D3D7D0"
    tinta = "#0B0F0C"
    tinta2 = "#363C37"
    gris = "#585F59"
    verde = "#0B7A3E"
    verde_suave = "#DDEFE3"
    amarillo = "#F7C948"
    amarillo_suave = "#FDF1C7"
    rojo = "#B42318"
    rojo_suave = "#FBE3DE"


FUENTES = {
    "Titulo": "fonts/Bricolage-800.ttf",
    "Texto": "fonts/Bricolage-500.ttf",
    "Mono": "fonts/MartianMono-400.ttf",
    "MonoB": "fonts/MartianMono-700.ttf",
}
RADIO = 12
MARCO = 2


def aplicar(page: ft.Page) -> None:
    page.fonts = dict(FUENTES)
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = C.hoja
    tema = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=C.verde,
            on_primary=C.blanco,
            secondary=C.amarillo,
            on_secondary=C.tinta,
            surface=C.blanco,
            surface_container_high=C.blanco,
            surface_tint=C.blanco,
            on_surface=C.tinta,
            error=C.rojo,
            outline=C.tinta,
        ),
        font_family="Texto",
        use_material3=True,
    )
    page.theme = page.dark_theme = tema


def titulo(t: str, size: int = 26, color: str = C.tinta, **kw) -> ft.Text:
    return ft.Text(t, size=size, font_family="Titulo", color=color, **kw)


def texto(t: str, size: int = 15, color: str = C.tinta, **kw) -> ft.Text:
    return ft.Text(t, size=size, font_family="Texto", color=color, **kw)


def cifra(t: str, size: int = 14, color: str = C.tinta, **kw) -> ft.Text:
    """El dinero: letra de ancho fijo, para que las columnas cuadren."""
    return ft.Text(t, size=size, font_family=kw.pop("font_family", "MonoB"), color=color, **kw)


def tarjeta(contenido: ft.Control, *, fondo: str = C.blanco, padding=16, **kw) -> ft.Container:
    return ft.Container(
        content=contenido,
        bgcolor=fondo,
        border=ft.border.all(MARCO, C.tinta),
        border_radius=RADIO,
        padding=padding,
        **kw,
    )


def boton(
    t: str,
    al_tocar=None,
    *,
    icono: str | None = None,
    tipo: str = "verde",
    expand: bool | int = False,
    alto: int = 52,
) -> ft.Container:
    fondo, letra = {
        "verde": (C.verde, C.blanco),
        "tinta": (C.tinta, C.hoja),
        "hueco": (C.blanco, C.tinta),
        "peligro": (C.rojo, C.blanco),
    }[tipo]
    hijos: list[ft.Control] = [ft.Icon(icono, color=letra, size=20)] if icono else []
    hijos.append(ft.Text(t, color=letra, size=15, font_family="Titulo"))
    return ft.Container(
        content=ft.Row(hijos, alignment=ft.MainAxisAlignment.CENTER, spacing=8, tight=True),
        bgcolor=fondo,
        border=ft.border.all(MARCO, C.tinta),
        border_radius=RADIO,
        height=alto,
        padding=ft.padding.symmetric(horizontal=14),
        alignment=ft.alignment.center,
        on_click=al_tocar,
        expand=expand,
        ink=True,
    )


def boton_icono(icono: str, al_tocar=None, *, ayuda: str, apagado: bool = False) -> ft.Container:
    return ft.Container(
        content=ft.Icon(icono, size=22, color=C.tinta),
        width=46,
        height=46,
        bgcolor=C.blanco,
        border=ft.border.all(MARCO, C.tinta),
        border_radius=RADIO,
        alignment=ft.alignment.center,
        on_click=None if apagado else al_tocar,
        opacity=0.35 if apagado else 1,
        tooltip=ayuda,
        ink=True,
    )


def barra(parte: float, color: str, alto: int = 12) -> ft.Control:
    """La barra de una categoría o de una meta, de 0 a 1."""
    p = round(max(0.0, min(1.0, parte)) * 1000)
    trozos = []
    if p:
        trozos.append(ft.Container(bgcolor=color, expand=p, height=alto))
    if p < 1000:
        trozos.append(ft.Container(bgcolor=C.hundido, expand=1000 - p, height=alto))
    # Primero la tinta y, dentro, el relleno ya recortado: con `border` y recorte juntos, las puntas salen mordidas.
    return ft.Container(
        content=ft.Container(ft.Row(trozos, spacing=0), border_radius=alto, clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
        bgcolor=C.tinta,
        border_radius=alto,
        padding=1.5,
        height=alto + 3,
    )
