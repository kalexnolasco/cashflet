"""Mes: lo que queda, cuánto sale al día y cómo va cada categoría."""

from __future__ import annotations

import flet as ft

from bote import en_base64
from cuentas import PASADO, Linea, Resumen, frase, resumir
from dinero import euros
from idioma import di
from meses import corta
from pantallas.comun import COLOR, boton, dibujo, hoja, paso_mes, vacio
from theme import C, barra, cifra, tarjeta, texto, titulo


class Mes:
    def __init__(self, app):
        self.app = app

    def build(self) -> ft.Control:
        r = resumir(self.app.datos, self.app.mes, self.app.hoy())
        piezas: list[ft.Control] = [paso_mes(self.app), self._bote(r)]
        if r.entra <= 0 and self.app.en_mes_actual:
            piezas.append(boton(di("Apuntar un ingreso"), lambda _: self.app.apuntar(tipo="ingreso"), tipo="hueco"))
        if r.pendientes:
            piezas.append(self._pendientes(r))
        con_algo = [x for x in r.lineas if x.gastado or x.tope is not None]
        if con_algo:
            piezas.append(titulo(di("En qué se va"), size=20))
            piezas += [self._linea(x) for x in con_algo]
        elif not r.gastos:
            piezas.append(
                vacio(
                    "compra", di("Aún no hay gastos"), di("Pulsa el + verde, escribe la cantidad y toca la categoría.")
                )
            )
        if r.gastos or r.ingresos:
            piezas.append(
                boton(
                    di("Cierre del mes") if r.cerrado else di("Resumen del mes"),
                    lambda _: self.app.ir("cierre"),
                    icono=ft.Icons.BAR_CHART_ROUNDED,
                    tipo="hueco",
                )
            )
        return hoja(*piezas)

    def _bote(self, r: Resumen) -> ft.Control:
        sin = r.entra <= 0
        mal = r.queda < 0 and not sin
        cuanto = r.gastos if sin else abs(r.queda)
        if sin:
            etiqueta = di("Llevas gastado") if not r.cerrado else di("Gastaste")
        elif r.cerrado:
            etiqueta = di("Te pasaste") if mal else di("Sobró")
        else:
            etiqueta = di("Te has pasado") if mal else di("Te queda")
        return tarjeta(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    texto(etiqueta, size=16, color=C.tinta2),
                                    cifra(
                                        euros(cuanto),
                                        size=30 if abs(cuanto) < 1_000_000 else 24,
                                        color=C.rojo if mal else C.tinta,
                                        font_family="Titulo",
                                    ),
                                    *(
                                        []
                                        if sin
                                        else [
                                            texto(di("de {x}", x=euros(r.entra, corto=True)), size=14, color=C.tinta2)
                                        ]
                                    ),
                                ],
                                spacing=0,
                                expand=True,
                            ),
                            ft.Image(src_base64=en_base64(r.lleno, r.estado), width=96, height=112),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    texto(frase(r), size=16),
                ],
                spacing=8,
                tight=True,
            ),
            fondo=C.rojo_suave if r.estado == PASADO else C.verde_suave,
        )

    def _pendientes(self, r: Resumen) -> ft.Control:
        """Lo que está por llegar: ya está descontado, y aquí se ve por qué."""
        filas = [
            ft.Row(
                [
                    texto(corta(d), size=14, color=C.gris, width=66, no_wrap=True),
                    texto(f.nombre, size=15, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    cifra(
                        ("+" if f.tipo == "ingreso" else "") + euros(f.cents),
                        size=13,
                        color=C.verde if f.tipo == "ingreso" else C.tinta,
                    ),
                ]
            )
            for d, f in r.pendientes
        ]
        return tarjeta(
            ft.Column(
                [
                    titulo(di("Por llegar"), size=17),
                    texto(di("Ya está contado arriba."), size=13, color=C.gris),
                    *filas,
                ],
                spacing=8,
                tight=True,
            )
        )

    def _linea(self, x: Linea) -> ft.Control:
        if x.tope is None:
            pie = texto(di("Sin tope"), size=13, color=C.gris)
        elif x.queda < 0:
            pie = texto(di("{x} de más", x=euros(-x.queda)), size=14, color=C.rojo)
        elif x.queda == 0:
            pie = texto(di("Justo en el tope"), size=14, color=C.tinta2)
        else:
            pie = texto(di("Quedan {x}", x=euros(x.queda)), size=14, color=C.verde)
        hijos: list[ft.Control] = [
            ft.Row(
                [
                    dibujo(x.categoria.icono),
                    ft.Column(
                        [
                            texto(x.categoria.nombre, size=16, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            pie,
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.Column(
                        [
                            cifra(euros(x.gastado), size=14),
                            *(
                                [texto(di("de {x}", x=euros(x.tope, corto=True)), size=13, color=C.gris)]
                                if x.tope is not None
                                else []
                            ),
                        ],
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                    ),
                ],
                spacing=12,
            )
        ]
        if x.tope is not None:
            hijos.append(barra(x.parte, COLOR[x.estado]))
        return tarjeta(
            ft.Column(hijos, spacing=10, tight=True),
            padding=14,
            on_click=lambda _: self.app.ver_categoria(x.categoria.id),
            ink=True,
        )
