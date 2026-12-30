"""Gastos: todo lo apuntado en el mes, día a día. Se toca para corregir."""

from __future__ import annotations

from itertools import groupby

import flet as ft

from datos import Movimiento
from dinero import euros
from iconos import ICONOS
from idioma import di
from meses import larga
from pantallas.comun import boton, dibujo, hoja, paso_mes, pildora, vacio
from theme import C, cifra, tarjeta, texto, titulo


class Gastos:
    def __init__(self, app):
        self.app = app
        self.cat: int | None = None

    def build(self) -> ft.Control:
        d = self.app.datos
        movs = d.movimientos(self.app.mes)
        cats = {c.id: c for c in d.categorias(archivadas=True)}
        metas = {m.id: m for m in d.metas()}
        self._agente = self.app.sincro.es_del_agente() if self.app.sincro else set()
        usadas = [c for c in cats.values() if any(m.categoria_id == c.id for m in movs) or c.id == self.cat]
        if self.cat not in cats:
            self.cat = None
        if self.cat is not None:
            movs = [m for m in movs if m.categoria_id == self.cat]
        piezas: list[ft.Control] = [paso_mes(self.app)]
        if usadas:
            piezas.append(
                ft.Row(
                    [
                        pildora(di("Todo"), self.cat is None, lambda _: self._filtrar(None)),
                        *[
                            pildora(
                                c.nombre,
                                c.id == self.cat,
                                lambda _, i=c.id: self._filtrar(i),
                                icono=ICONOS.get(c.icono, ICONOS["otros"])[0],
                            )
                            for c in usadas
                        ],
                    ],
                    scroll=ft.ScrollMode.HIDDEN,
                    spacing=6,
                )
            )
        if not movs:
            piezas.append(
                vacio(
                    "otros",
                    di("Nada apuntado"),
                    di("Lo que apuntes este mes sale aquí, día a día.")
                    if self.app.en_mes_actual
                    else di("Ese mes no apuntaste nada."),
                    boton(di("Apuntar un gasto"), lambda _: self.app.apuntar()) if self.app.en_mes_actual else None,
                )  # fmt: skip
            )
        for fecha, grupo in groupby(movs, key=lambda m: m.fecha):
            grupo = list(grupo)
            gastado = sum(m.cents for m in grupo if m.tipo == "gasto")
            piezas.append(
                ft.Row(
                    [
                        titulo(larga(fecha, self.app.hoy()), size=16, expand=True),
                        *([texto(euros(gastado), size=14, color=C.gris)] if gastado else []),
                    ]
                )
            )
            piezas.append(
                tarjeta(
                    ft.Column([self._fila(m, cats, metas) for m in grupo], spacing=0, tight=True),
                    padding=ft.padding.symmetric(vertical=4, horizontal=6),
                )
            )
        return hoja(*piezas)

    def _filtrar(self, cid: int | None):
        self.cat = cid
        self.app.refrescar()

    def _fila(self, m: Movimiento, cats, metas) -> ft.Control:
        if m.tipo == "gasto":
            c = cats.get(m.categoria_id)
            nombre, icono = (c.nombre, c.icono) if c else (di("Sin categoría"), "otros")
            importe, color = (euros(m.cents), C.tinta) if m.cents > 0 else ("+" + euros(-m.cents), C.verde)
        elif m.tipo == "ingreso":
            nombre, icono, importe, color = di("Ingreso"), "deudas", "+" + euros(m.cents), C.verde
        else:
            meta = metas.get(m.meta_id)
            nombre, icono = (meta.nombre, meta.icono) if meta else (di("Meta"), "ahorro")
            nombre = (di("Guardado: ") if m.cents > 0 else di("Sacado de ")) + nombre
            importe, color = euros(abs(m.cents)), C.tinta2
        sub = [
            t
            for t in (
                m.nota,
                di("Fijo") if m.fijo_id else "",
                di("Devolución") if m.tipo == "gasto" and m.cents < 0 else "",
                di("Agente") if m.id in self._agente else "",
            )
            if t
        ]
        return ft.Container(
            ft.Row(
                [
                    dibujo(icono, 38),
                    ft.Column(
                        [
                            texto(nombre, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            *(
                                [
                                    texto(
                                        " · ".join(sub),
                                        size=13,
                                        color=C.gris,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    )
                                ]
                                if sub
                                else []
                            ),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    cifra(importe, size=13, color=color),
                ],
                spacing=10,
            ),
            padding=8,
            border_radius=8,
            on_click=lambda _: self.app.abrir(m),
            ink=True,
        )
