"""El cierre del mes: una tarjeta para mirar o para enseñar con o sin cantidades."""

from __future__ import annotations

from datetime import datetime

import flet as ft

import imagen
from bote import en_base64
from cuentas import Linea, Resumen, comparar, resumir
from dinero import euros
from idioma import di
from pantallas.comun import COLOR, Opciones, boton, cabecera, dibujo, escribir, hoja
from textos_cierre import dicho, gastadas
from theme import C, barra, cifra, tarjeta, texto, titulo


class Cierre:
    def __init__(self, app):
        self.app = app
        self.ver = True

    def build(self) -> ft.Control:
        r = resumir(self.app.datos, self.app.mes, self.app.hoy())
        return hoja(
            cabecera(di("Cierre") if r.cerrado else di("Resumen"), self.app.atras),
            Opciones([(True, di("Con cantidades")), (False, di("Sin cantidades"))], self.ver, self._cambiar).fila,
            self._tarjeta(r),
            boton(di("Guardar la imagen"), lambda _: self._guardar(r), icono=ft.Icons.IMAGE_ROUNDED),
            texto(
                di("Va a Descargas, lista para mandar. Sin cantidades solo salen porcentajes."), size=14, color=C.gris
            ),
        )

    def _cambiar(self, v: bool):
        self.ver = v
        self.app.refrescar()

    def _guardar(self, r: Resumen):
        nombre = (
            f"cashflet-{r.mes.nombre}-{r.mes.anio}{'' if self.ver else '-sin-cantidades'}-{datetime.now():%H%M%S}.png"
        )
        escribir(self.app.page, nombre, imagen.cierre(r, con_cantidades=self.ver), di("la imagen"))

    def _tarjeta(self, r: Resumen) -> ft.Control:
        lineas = gastadas(r)
        total = sum(x.gastado for x in lineas)
        piezas: list[ft.Control] = [
            ft.Row(
                [
                    ft.Column(
                        [
                            titulo(f"{r.mes.nombre} {r.mes.anio}".capitalize(), size=24),
                            texto(dicho(r, self.ver), size=15),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Image(src_base64=en_base64(r.lleno, r.estado), width=76, height=88),
                ]
            )
        ]
        if self.ver:
            piezas.append(
                ft.Row(
                    [
                        self._dato(di("Entró"), r.ingresos),
                        self._dato(di("Salió"), r.gastos),
                        self._dato(di("Guardado"), r.ahorro),
                    ],
                    spacing=8,
                )
            )
            dif = comparar(self.app.datos, r) if r.cerrado else None
            if dif:
                piezas.append(
                    texto(
                        di(
                            "Gastaste {x} más que el mes anterior."
                            if dif > 0
                            else "Gastaste {x} menos que el mes anterior.",
                            x=euros(abs(dif), corto=True),
                        ),
                        size=14,
                    )
                )
        piezas += [self._linea(x, total) for x in lineas]
        piezas.append(texto("cash.kalexnolasco.com", size=12, color=C.gris, text_align=ft.TextAlign.CENTER))
        return tarjeta(ft.Column(piezas, spacing=12, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))

    def _dato(self, nombre: str, cents: int) -> ft.Control:
        return ft.Container(
            ft.Column(
                [
                    texto(nombre, size=13, color=C.tinta2),
                    cifra(euros(cents, corto=True), size=15, font_family="Titulo", no_wrap=True),
                ],
                spacing=2,
                tight=True,
            ),
            bgcolor=C.verde_suave,
            border_radius=10,
            padding=10,
            expand=True,
        )

    def _linea(self, x: Linea, total: int) -> ft.Control:
        parte = x.gastado / total
        derecha = euros(x.gastado) if self.ver else f"{parte * 100:.0f} %"
        return ft.Row(
            [
                dibujo(x.categoria.icono, 34),
                ft.Column(
                    [
                        ft.Row(
                            [
                                texto(
                                    x.categoria.nombre,
                                    size=14,
                                    expand=True,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                cifra(derecha, size=12),
                            ]
                        ),
                        barra(parte, COLOR[x.estado], alto=7),
                    ],
                    spacing=3,
                    expand=True,
                ),
            ],
            spacing=10,
        )
