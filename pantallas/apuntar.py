"""Apuntar: cantidad, categoría y listo. La misma pantalla sirve para corregir."""

from __future__ import annotations

import contextlib
from datetime import date, datetime

import flet as ft

import dinero
from cuentas import resumir
from datos import Movimiento
from idioma import di
from meses import larga
from pantallas.comun import Opciones, aviso, boton, campo, confirmar, dialogo, dibujo, pildora
from theme import MARCO, RADIO, C, boton_icono, cifra, texto, titulo

TIPOS = [("gasto", "Gasto"), ("ingreso", "Ingreso"), ("devolucion", "Me devuelven")]
TECLAS = ("123", "456", "789", ",0⌫")


class Apuntar:
    def __init__(self, app):
        self.app = app
        self.nuevo()

    def nuevo(self, tipo: str = "gasto") -> None:
        self.mov: Movimiento | None = None
        self.tipo, self.escrito, self.nota, self.cat = tipo, "", "", None
        self.fecha: date = self.app.hoy()

    def editar(self, m: Movimiento) -> None:
        self.mov, self.escrito = m, dinero.editable(abs(m.cents))
        self.tipo = "devolucion" if m.tipo == "gasto" and m.cents < 0 else m.tipo
        self.nota, self.cat, self.fecha = m.nota, m.categoria_id, m.fecha

    # ── pintar ──
    def build(self) -> ft.Control:
        self._cifra = cifra("", size=44, font_family="Titulo", text_align=ft.TextAlign.CENTER)
        self._poner_cifra()
        if self.mov:
            cab: ft.Control = titulo(
                di("Corregir devolución") if self.tipo == "devolucion" else di("Corregir"), size=24, expand=True
            )
        else:
            cab = ft.Container(
                Opciones([(k, di(n)) for k, n in TIPOS], self.tipo, self._cambiar_tipo).fila, expand=True
            )
        arriba: list[ft.Control] = [boton_icono(ft.Icons.CLOSE, lambda _: self.app.atras(), ayuda=di("Cerrar")), cab]
        if self.mov:
            arriba.append(boton_icono(ft.Icons.DELETE_OUTLINE, self._borrar, ayuda=di("Borrar")))
        detalles = ft.Row(
            [
                pildora(larga(self.fecha, self.app.hoy()), False, self._pedir_fecha, icono=ft.Icons.EVENT),
                pildora(self._nota_corta(), False, self._pedir_nota, icono=ft.Icons.EDIT_NOTE),
            ],
            spacing=8,
            tight=True,
        )
        girado = (self.app.page.width or 0) > (self.app.page.height or 1)
        abajo: list[ft.Control] = [self._teclado(38 if girado else 50)]
        if self.mov:
            abajo.insert(0, boton(di("Guardar"), lambda _: self._guardar()))
        elif self.tipo == "ingreso":
            abajo.insert(0, boton(di("Apuntar ingreso"), lambda _: self._guardar()))
        if girado:  # tumbado no cabe uno encima del otro: el teclado, a un lado
            return ft.Row(
                [
                    ft.Column([ft.Row(arriba, spacing=12), ft.Container(self._categorias(), expand=True)], expand=3),
                    ft.Column(
                        [ft.Container(self._cifra, alignment=ft.alignment.center), detalles, *abajo],
                        spacing=6,
                        expand=2,
                        scroll=ft.ScrollMode.AUTO,
                    ),
                ],
                spacing=16,
                expand=True,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        return ft.Column(
            [
                ft.Row(arriba, spacing=12),
                ft.Container(self._cifra, alignment=ft.alignment.center, padding=ft.padding.only(top=4)),
                ft.Container(detalles, alignment=ft.alignment.center),
                ft.Container(self._categorias(), expand=True),
                *abajo,
                ft.Container(height=4),
            ],
            spacing=10,
            expand=True,
        )

    def _poner_cifra(self):
        self._cifra.value = f"{self._bonito()} €"
        self._cifra.color = C.tinta if self.escrito else C.gris

    def _bonito(self) -> str:
        """Lo tecleado con sus puntos de miles, sin tocar los decimales a medias."""
        entero, coma, deci = (self.escrito or "0").partition(",")
        return f"{int(entero):,}".replace(",", ".") + coma + deci

    def _nota_corta(self) -> str:
        return di("Nota") if not self.nota else (self.nota if len(self.nota) <= 16 else self.nota[:15] + "…")

    def _categorias(self) -> ft.Control:
        if self.tipo == "ingreso":
            return ft.Column(
                [
                    texto(
                        di("¿Lo cobras todos los meses? Ponlo en Ajustes, en «Fijos», y se apunta solo."),
                        color=C.tinta2,
                        text_align=ft.TextAlign.CENTER,
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        cats = self.app.datos.categorias()
        actual = self.app.datos.categoria(self.cat)
        if actual and actual.archivada:
            cats.append(actual)
        celdas = [
            ft.Container(
                ft.Column(
                    [
                        dibujo(c.icono, 40),
                        texto(
                            c.nombre,
                            size=12,
                            color=C.blanco if c.id == self.cat else C.tinta,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                    spacing=4,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=C.verde if c.id == self.cat else C.blanco,
                border=ft.border.all(MARCO, C.tinta),
                border_radius=RADIO,
                padding=4,
                on_click=lambda _, c=c: self._tocar(c.id),
                ink=True,
            )
            for c in cats
        ]
        celdas.append(
            ft.Container(
                ft.Column(
                    [ft.Icon(ft.Icons.ADD, size=26, color=C.tinta), texto(di("Nueva"), size=12)],
                    spacing=4,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                border=ft.border.all(1.5, C.borde),
                border_radius=RADIO,
                on_click=lambda _: self.app.pantallas["categorias"].formulario(None, self._elegir_nueva),
                ink=True,
            )
        )
        return ft.GridView(celdas, runs_count=4, spacing=8, run_spacing=8, child_aspect_ratio=1.0, expand=True)

    def _teclado(self, alto: int = 50) -> ft.Control:
        def tecla(t: str) -> ft.Control:
            cara = ft.Icon(ft.Icons.BACKSPACE_OUTLINED, size=24, color=C.tinta) if t == "⌫" else titulo(t, size=24)
            return ft.Container(
                cara,
                expand=True,
                height=alto,
                bgcolor=C.blanco if t.isdigit() else C.hundido,
                border=ft.border.all(1.5, C.tinta),
                border_radius=RADIO,
                alignment=ft.alignment.center,
                on_click=lambda _, t=t: self._teclear(t),
                tooltip=di("Borrar cifra") if t == "⌫" else None,
                ink=True,
            )

        return ft.Column([ft.Row([tecla(t) for t in fila], spacing=6) for fila in TECLAS], spacing=6, tight=True)

    # ── tocar ──
    def _teclear(self, t: str):
        self.escrito = dinero.teclear(self.escrito, t)
        self._poner_cifra()
        with contextlib.suppress(Exception):
            self._cifra.update()

    def _cambiar_tipo(self, t: str):
        self.tipo = t
        self.app.refrescar()

    def _elegir_nueva(self, cid: int):
        """Se acaba de crear una categoría desde aquí: si ya hay cantidad, se apunta en ella."""
        if self.escrito and not self.mov:
            self._tocar(cid)
        else:
            self.cat = cid if self.mov else None
            self.app.refrescar()

    def _tocar(self, cid: int):
        self.cat = cid
        if self.mov:
            self.app.refrescar()
        elif not self._guardar():
            self.cat = None

    def _guardar(self) -> bool:
        cents = dinero.leer(self.escrito)
        if not cents:
            aviso(self.app.page, di("Primero, la cantidad."), tipo="info")
            return False
        datos = self.app.datos
        cat = None if self.tipo == "ingreso" else self.cat
        if self.tipo == "devolucion":
            cents = -cents
        if self.mov:
            datos.corregir(self.mov.id, cents, self.fecha, cat, self.nota)
            self.app.volver_de_apuntar(self.fecha)
            aviso(self.app.page, di("Corregido."))
            return True
        mid = datos.apuntar(
            "ingreso" if self.tipo == "ingreso" else "gasto", cents, self.fecha, categoria_id=cat, nota=self.nota
        )

        def deshacer():
            datos.borrar(mid)
            self.app.refrescar()

        dicho = self._dicho(cents, cat)
        self.app.volver_de_apuntar(self.fecha)
        aviso(self.app.page, dicho, deshacer=deshacer)
        return True

    def _dicho(self, cents: int, cat: int | None) -> str:
        """«12,50 € en Compra. Quedan 15 €.»"""
        if cat is None:
            return di("Ingreso de {x} apuntado.", x=dinero.euros(cents, corto=True))
        r = resumir(self.app.datos, self.app.datos.mes(self.fecha), self.app.hoy())
        x = next(x for x in r.lineas if x.categoria.id == cat)
        cuanto = dinero.euros(abs(cents), corto=True)
        base = di("{x} en {cat}." if cents > 0 else "{x} de vuelta en {cat}.", x=cuanto, cat=x.categoria.nombre)
        if x.queda is None:
            return base
        if x.queda < 0:
            return base + " " + di("Te pasas {x}.", x=dinero.euros(-x.queda, corto=True))
        return base + " " + di("Quedan {x}.", x=dinero.euros(x.queda, corto=True))

    def _borrar(self, _=None):
        def si():
            self.app.datos.borrar(self.mov.id)
            self.app.volver_de_apuntar(None)
            aviso(self.app.page, di("Borrado."))

        confirmar(self.app.page, di("¿Borrar este apunte?"), di("No se puede deshacer."), di("Borrar"), si)

    def _pedir_fecha(self, _=None):
        hoy = self.app.hoy()

        def cambiar(e):
            v = e.control.value
            self.fecha = v.date() if isinstance(v, datetime) else v
            self.app.refrescar()

        self.app.page.open(
            ft.DatePicker(
                value=datetime(self.fecha.year, self.fecha.month, self.fecha.day),
                first_date=datetime(hoy.year - 5, 1, 1),
                # Lo que aún no ha pasado va en «Fijos», no aquí.
                last_date=datetime(hoy.year, hoy.month, hoy.day),
                help_text=di("¿Qué día fue?"),
                cancel_text=di("Cancelar"),
                confirm_text=di("Aceptar"),
                on_change=cambiar,
            )
        )

    def _pedir_nota(self, _=None):
        c = campo(di("Nota"), self.nota, max_length=80, autofocus=True)

        def si():
            self.nota = (c.value or "").strip()
            self.app.refrescar()

        dialogo(self.app.page, di("¿Qué fue?"), c, di("Poner"), si)
