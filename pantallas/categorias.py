"""Categorías y sus topes."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from datos import Categoria
from dinero import euros
from pantallas.comun import (
    ElegirIcono,
    aviso,
    boton,
    cabecera,
    campo,
    campo_euros,
    confirmar,
    dialogo,
    dibujo,
    error_en,
    hoja,
    leer_euros,
    leer_nombre,
)
from theme import C, cifra, tarjeta, texto


class Categorias:
    def __init__(self, app):
        self.app = app

    def build(self) -> ft.Control:
        d = self.app.datos
        topes = d.topes(d.mes(self.app.hoy()))
        cats = d.categorias()
        total = sum(topes.get(c.id) or 0 for c in cats)
        return hoja(
            cabecera("Categorías", self.app.atras),
            texto(f"Entre todas suman {euros(total, corto=True)} al mes.", color=C.tinta2),
            *[self._fila(c, topes.get(c.id)) for c in cats],
            boton("Nueva categoría", lambda _: self.formulario(None), icono=ft.Icons.ADD, tipo="hueco"),
        )

    def _fila(self, c: Categoria, tope: int | None) -> ft.Control:
        return tarjeta(
            ft.Row(
                [
                    dibujo(c.icono),
                    texto(c.nombre, size=16, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    cifra(euros(tope, corto=True), size=14)
                    if tope is not None
                    else texto("Sin tope", size=14, color=C.gris),
                ],
                spacing=12,
            ),
            padding=12,
            on_click=lambda _: self.formulario(c),
            ink=True,
        )

    def formulario(self, c: Categoria | None, al_crear: Callable[[int], None] | None = None):
        d = self.app.datos
        hoy = self.app.hoy()
        tope0 = d.topes(d.mes(hoy)).get(c.id) if c else None
        nombre = campo("Nombre", c.nombre if c else "", max_length=40)
        tope = campo_euros("Tope al mes (opcional)", tope0)
        icono = ElegirIcono(c.icono if c else "otros")

        def si():
            n = leer_nombre(nombre)
            vale, cents = leer_euros(tope, vacio_vale=True)
            if not (n and vale):
                return False
            if any(x.nombre.lower() == n.lower() and (c is None or x.id != c.id) for x in d.categorias()):
                error_en(nombre, "Ya tienes una con ese nombre")
                return False
            cid = d.guardar_categoria(n, icono.clave, cents, hoy, c.id if c else None)
            if al_crear:
                al_crear(cid)
            else:
                self.app.refrescar()

        def borrar():
            fijos = [f.nombre for f in d.fijos() if f.categoria_id == c.id]
            extra = f" Dejará de apuntarse cada mes: {', '.join(fijos)}." if fijos else ""

            def quitar():
                d.quitar_categoria(c.id)
                self.app.refrescar()
                aviso(self.app.page, f"{c.nombre}: quitada.")

            confirmar(
                self.app.page,
                f"¿Quitar {c.nombre}?",
                "Lo que ya apuntaste se queda en su mes." + extra,
                "Quitar",
                quitar,
            )

        dialogo(
            self.app.page,
            "Cambiar categoría" if c else "Nueva categoría",
            ft.Column([nombre, tope, icono.fila], spacing=12, tight=True, scroll=ft.ScrollMode.AUTO),
            "Guardar",
            si,
            borrar=borrar if c else None,
        )
