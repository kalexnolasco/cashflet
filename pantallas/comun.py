"""Piezas que comparten las pantallas: avisos, diálogos, cabeceras y campos."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import flet as ft

import dinero
from cuentas import BIEN, CERCA, PASADO
from iconos import ICONOS, OTRO
from idioma import di
from theme import MARCO, RADIO, C, boton, boton_icono, texto, titulo

#: Color de la barra según cómo va.
COLOR = {BIEN: C.verde, CERCA: C.amarillo, PASADO: C.rojo}


def ancho(page: ft.Page) -> int:
    """Lo que puede medir un diálogo en esta pantalla."""
    w = getattr(page, "width", None)
    return int(max(240, min(420, w - 80))) if isinstance(w, (int, float)) and w else 300


def aviso(page: ft.Page, mensaje: str, *, tipo: str = "ok", deshacer: Callable | None = None) -> None:
    fondo = {"ok": C.verde, "error": C.rojo, "info": C.tinta}[tipo]
    barra = ft.SnackBar(
        content=ft.Text(mensaje, color=C.blanco, size=15, font_family="Texto"),
        bgcolor=fondo,
        duration=5000 if deshacer or tipo == "error" else 2800,
        behavior=ft.SnackBarBehavior.FLOATING,
        margin=ft.margin.only(left=16, right=16, bottom=88),  # por encima de la barra de abajo
        shape=ft.RoundedRectangleBorder(radius=RADIO),
        action=di("Deshacer") if deshacer else None,
        action_color=C.amarillo,
        on_action=(lambda _: deshacer()) if deshacer else None,
    )
    with contextlib.suppress(Exception):
        page.open(barra)


def dialogo(
    page: ft.Page,
    cabeza: str,
    cuerpo: ft.Control,
    si: str,
    al_si: Callable[[], Any],
    *,
    peligro: bool = False,
    borrar: Callable[[], Any] | None = None,
) -> ft.AlertDialog:
    """Un diálogo de la casa. Si `al_si` devuelve False, no se cierra (hay algo que corregir)."""

    hecho = [False]  # un doble toque en «Guardar» no puede guardar dos veces

    def aceptar(_):
        if not hecho[0]:
            hecho[0] = True
            if al_si() is False:
                hecho[0] = False
            else:
                page.close(dlg)

    def fuera(_):
        if not hecho[0]:
            hecho[0] = True
            page.close(dlg)
            borrar()

    acciones: list[ft.Control] = [
        ft.Row(
            [
                boton(di("Cancelar"), lambda _: page.close(dlg), tipo="hueco", expand=True, alto=48),
                boton(si, aceptar, tipo="peligro" if peligro else "verde", expand=True, alto=48),
            ],
            spacing=10,
        )
    ]
    if isinstance(cuerpo, ft.Column) and cuerpo.scroll:
        # La etiqueta de un campo asoma por encima de él: sin este hueco, el primero la lleva cortada.
        cuerpo.controls.insert(0, ft.Container(height=0))
    if borrar:
        acciones.append(
            ft.Container(
                texto(di("Quitar"), color=C.rojo, size=15),
                on_click=fuera,
                alignment=ft.alignment.center,
                height=48,
                border_radius=RADIO,
                ink=True,
            )
        )
    dlg = ft.AlertDialog(
        modal=True,
        bgcolor=C.blanco,
        shape=ft.RoundedRectangleBorder(radius=RADIO),
        title=titulo(cabeza, size=21),
        content=ft.Container(cuerpo, width=ancho(page)),
        actions=[ft.Column(acciones, spacing=4, tight=True)],
        inset_padding=ft.padding.symmetric(horizontal=20, vertical=20),
    )
    page.open(dlg)
    return dlg


def confirmar(page: ft.Page, cabeza: str, cuerpo: str, si: str, al_si: Callable[[], Any], *, peligro=True):
    return dialogo(page, cabeza, texto(cuerpo, color=C.tinta2), si, al_si, peligro=peligro)


def campo(etiqueta: str, valor: str = "", *, numero: bool = False, **kw) -> ft.TextField:
    return ft.TextField(
        label=etiqueta,
        value=valor,
        keyboard_type=ft.KeyboardType.NUMBER if numero else ft.KeyboardType.TEXT,
        capitalization=None if numero else ft.TextCapitalization.SENTENCES,
        border_color=C.tinta,
        focused_border_color=C.verde,
        focused_border_width=MARCO,
        border_radius=RADIO,
        bgcolor=C.blanco,
        color=C.tinta,
        label_style=ft.TextStyle(color=C.gris, font_family="Texto"),
        text_style=ft.TextStyle(font_family="MonoB" if numero else "Texto", size=16),
        suffix_text=kw.pop("suffix_text", None),
        **kw,
    )


def campo_euros(etiqueta: str, cents: int | None = None, *, coma: bool = True, **kw) -> ft.TextField:
    """Un campo de dinero. Lleva su propia tecla de coma: hay teclados de Android que en los números no la ponen."""

    def poner_coma(_):
        if "," not in (c.value or ""):
            c.value = (c.value or "0") + ","
            c.update()

    c = campo(etiqueta, dinero.editable(cents), numero=True, suffix_text="€", **kw)
    if coma:
        c.suffix_icon = ft.Container(
            ft.Container(
                titulo(",", size=20),
                width=36,
                height=36,
                bgcolor=C.hundido,
                border=ft.border.all(1, C.borde),
                border_radius=8,
                alignment=ft.alignment.center,
            ),
            width=48,
            height=48,
            alignment=ft.alignment.center,
            on_click=poner_coma,
            tooltip=di("Poner la coma"),
        )
    return c


def error_en(c: ft.TextField, mensaje: str | None) -> None:
    c.error_text = mensaje
    with contextlib.suppress(Exception):
        c.update()


def leer_euros(c: ft.TextField, *, vacio_vale: bool = False) -> tuple[bool, int | None]:
    """(vale, céntimos). Si no vale, lo dice debajo del campo."""
    if not (c.value or "").strip():
        error_en(c, None if vacio_vale else di("Pon una cantidad"))
        return vacio_vale, None
    cents = dinero.leer(c.value)
    if cents is None or (cents == 0 and not vacio_vale):
        error_en(c, di("Escríbela así: 12,50"))
        return False, None
    error_en(c, None)
    return True, cents


def leer_nombre(c: ft.TextField) -> str | None:
    n = " ".join((c.value or "").split())[:40]
    error_en(c, None if n else di("Ponle un nombre"))
    return n or None


def dibujo(icono: str, tam: int = 42) -> ft.Container:
    """El cuadradito de color con el icono de una categoría o una meta."""
    simbolo, fondo, _ = ICONOS.get(icono, OTRO)
    return ft.Container(
        ft.Icon(simbolo, size=int(tam * 0.55), color=C.tinta),
        width=tam,
        height=tam,
        bgcolor=fondo,
        border=ft.border.all(1.5, C.tinta),
        border_radius=10,
        alignment=ft.alignment.center,
    )


class ElegirIcono:
    """Una tira de iconos; `clave` es el elegido."""

    def __init__(self, clave: str = "otros"):
        self.clave = clave if clave in ICONOS else "otros"
        self.fila = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self._pintar()

    def _pintar(self):
        self.fila.controls = [
            ft.Container(
                ft.Icon(simbolo, size=22, color=C.blanco if k == self.clave else C.tinta),
                width=44,
                height=44,
                bgcolor=C.verde if k == self.clave else fondo,
                border=ft.border.all(MARCO if k == self.clave else 1, C.tinta),
                border_radius=10,
                alignment=ft.alignment.center,
                on_click=lambda _, k=k: self._elegir(k),
                tooltip=di(nombre),
            )
            for k, (simbolo, fondo, nombre) in ICONOS.items()
        ]

    def _elegir(self, k: str):
        self.clave = k
        self._pintar()
        with contextlib.suppress(Exception):
            self.fila.update()


class Opciones:
    """Unas pocas opciones en píldoras; `valor` es la elegida."""

    def __init__(self, opciones: list[tuple[Any, str]], valor: Any, al_cambiar: Callable | None = None):
        self.opciones, self.valor, self.al_cambiar = opciones, valor, al_cambiar
        self.fila = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self._pintar()

    def _pintar(self):
        self.fila.controls = [pildora(t, v == self.valor, lambda _, v=v: self._elegir(v)) for v, t in self.opciones]

    def _elegir(self, v: Any):
        self.valor = v
        self._pintar()
        with contextlib.suppress(Exception):
            self.fila.update()
        if self.al_cambiar:
            self.al_cambiar(v)


def pildora(t: str, activa: bool, al_tocar=None, *, icono: str | None = None) -> ft.Container:
    letra = C.blanco if activa else C.tinta
    hijos: list[ft.Control] = [ft.Icon(icono, size=18, color=letra)] if icono else []
    hijos.append(texto(t, size=14, color=letra))
    return ft.Container(
        ft.Row(hijos, spacing=6, tight=True),
        bgcolor=C.verde if activa else C.blanco,
        border=ft.border.all(1.5, C.tinta),
        border_radius=99,
        height=42,
        padding=ft.padding.symmetric(horizontal=14),
        on_click=al_tocar,
        ink=True,
    )


def cabecera(t: str, atras: Callable | None = None, derecha: ft.Control | None = None) -> ft.Control:
    fila: list[ft.Control] = []
    if atras:
        fila.append(boton_icono(ft.Icons.ARROW_BACK, lambda _: atras(), ayuda=di("Volver")))
    fila.append(ft.Container(titulo(t, size=28), expand=True))
    if derecha:
        fila.append(derecha)
    return ft.Row(fila, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def paso_mes(app) -> ft.Control:
    """‹ diciembre ›: cambia el mes que se mira en Mes y en Gastos."""
    m = app.mes
    sub = [] if m.natural else [texto(m.rango, size=12, color=C.gris)]
    anio = f" {m.anio}" if m.anio != app.hoy().year else ""
    return ft.Row(
        [
            boton_icono(ft.Icons.CHEVRON_LEFT, lambda _: app.mover_mes(-1), ayuda=di("Mes anterior")),
            ft.Column(
                [titulo((m.nombre + anio).capitalize(), size=22), *sub],
                spacing=0,
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            boton_icono(
                ft.Icons.CHEVRON_RIGHT, lambda _: app.mover_mes(1), ayuda=di("Mes siguiente"), apagado=app.en_mes_actual
            ),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def vacio(icono: str, t: str, cuerpo: str, accion: ft.Control | None = None) -> ft.Control:
    return ft.Container(
        ft.Column(
            [
                dibujo(icono, 72),
                titulo(t, size=20, text_align=ft.TextAlign.CENTER),
                texto(cuerpo, color=C.tinta2, text_align=ft.TextAlign.CENTER),
                *([accion] if accion else []),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(vertical=32, horizontal=8),
        alignment=ft.alignment.center,
    )


def hoja(*controles: ft.Control) -> ft.Column:
    """El cuerpo de una pantalla: baja con el dedo y deja aire al final."""
    return ft.Column([*controles, ft.Container(height=20)], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)


def carpetas() -> list[Path]:
    """Dónde dejar la copia, por orden: Descargas del móvil, Descargas del PC y, si no, la carpeta de la app."""
    out = [Path("/storage/emulated/0/Download"), Path("/sdcard/Download")] if "ANDROID_ROOT" in os.environ else []
    if not out:
        out.append(Path.home() / "Downloads")
    out.append(Path(os.environ.get("FLET_APP_STORAGE_DATA") or os.getcwd()))
    return out


def dejar(nombre: str, crudo: bytes) -> Path | None:
    for c in carpetas():
        try:
            c.mkdir(parents=True, exist_ok=True)
            (c / nombre).write_bytes(crudo)
            return c / nombre
        except OSError:
            continue
    return None


def escribir(page: ft.Page, nombre: str, crudo: bytes, que: str) -> None:
    donde = dejar(nombre, crudo)
    if donde is None:
        aviso(page, di("No se pudo guardar {que}.", que=que), tipo="error")
    elif donde.parent.name.startswith("Download"):
        aviso(page, di("En Descargas: {nombre}", nombre=nombre))
    else:
        aviso(page, di("Solo se pudo guardar dentro de la app: {donde}", donde=donde), tipo="error")
