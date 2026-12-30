"""Cada mes: el sueldo, el alquiler, la luz… Se apuntan solos el día que toca."""

from __future__ import annotations

import contextlib
from datetime import date

import flet as ft

from datos import Fijo
from dinero import euros
from idioma import di
from meses import mover, nombre_mes
from pantallas.comun import (
    Opciones,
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
from theme import C, cifra, tarjeta, texto, titulo

CADA = [(1, "Cada mes"), (2, "2 meses"), (3, "3 meses"), (6, "6 meses"), (12, "Un año")]


def cuando(f: Fijo, hoy: date) -> str:
    """«cada año, en marzo», «cada 2 meses, el próximo en enero»."""
    k = next(k for k in range(12) if f.toca(*mover(hoy.year, hoy.month, k)))
    mes = nombre_mes(mover(hoy.year, hoy.month, k)[1])
    return di("cada año, en {mes}", mes=mes) if f.cada == 12 else di("cada {n} meses, toca en {mes}", n=f.cada, mes=mes)


class Fijos:
    def __init__(self, app):
        self.app = app

    def build(self) -> ft.Control:
        fijos = self.app.datos.fijos()
        piezas: list[ft.Control] = [
            cabecera(di("Fijos"), self.app.atras),
            texto(
                di("Se apuntan solos el día que toca. Los que faltan ya están descontados de lo que te queda."),
                color=C.tinta2,
            ),
        ]
        piezas += self.lista(fijos)
        return hoja(*piezas, *self.botones())

    def botones(self) -> list[ft.Control]:
        return [
            boton(di("Añadir un gasto"), lambda _: self.formulario("gasto"), icono=ft.Icons.ADD, tipo="hueco"),
            boton(di("Añadir un ingreso"), lambda _: self.formulario("ingreso"), icono=ft.Icons.ADD, tipo="hueco"),
        ]

    def lista(self, fijos: list[Fijo]) -> list[ft.Control]:
        out: list[ft.Control] = []
        for tipo, nombre in (("ingreso", di("Entra")), ("gasto", di("Sale"))):
            suyos = [f for f in fijos if f.tipo == tipo]
            if suyos:
                # Lo de cada año o cada dos meses, repartido.
                total = euros(sum(f.cents // f.cada for f in suyos), corto=True) + di(" al mes")
                out.append(ft.Row([titulo(nombre, size=18, expand=True), cifra(total, size=14)]))
                out += [self._fila(f) for f in suyos]
        return out

    def _fila(self, f: Fijo) -> ft.Control:
        c = self.app.datos.categoria(f.categoria_id)
        sub = " · ".join(
            [di("Día {n}", n=f.dia), *([cuando(f, self.app.hoy())] if f.cada > 1 else []), *([c.nombre] if c else [])]
        )
        return tarjeta(
            ft.Row(
                [
                    dibujo(c.icono if c else "deudas"),
                    ft.Column(
                        [
                            texto(f.nombre, size=16, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            texto(sub, size=13, color=C.gris),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    cifra(euros(f.cents), size=13, color=C.verde if f.tipo == "ingreso" else C.tinta),
                ],
                spacing=12,
            ),
            padding=12,
            on_click=lambda _: self.formulario(f.tipo, f),
            ink=True,
        )

    def formulario(self, tipo: str, f: Fijo | None = None):
        d = self.app.datos
        cats = d.categorias()
        gasto = tipo == "gasto"
        if gasto and not cats:
            aviso(self.app.page, di("Antes crea una categoría."), tipo="info")
            return
        nombre = campo(di("Nombre"), f.nombre if f else ("" if gasto else di("Sueldo")), max_length=40)
        cuanto = campo_euros(di("Cantidad"), f.cents if f else None)
        dia = campo(di("Día del mes"), str(f.dia) if f else "1", numero=True, max_length=2)
        cat = Opciones([(c.id, c.nombre) for c in cats], f.categoria_id if f else (cats[0].id if cats else None))

        proxima = ft.Container(visible=False)
        meses_op: list[Opciones | None] = [None]

        def pintar_proxima(cada: int):
            h = self.app.hoy()
            if cada == 1:
                meses_op[0], proxima.visible = None, False
            else:
                ops = []
                for k in range(cada):
                    a, m = mover(h.year, h.month, k)
                    ops.append(((a * 12 + m - 1) % cada, nombre_mes(m).capitalize()))
                actual = f.fase % cada if f and f.cada == cada else ops[0][0]
                meses_op[0] = Opciones(ops, actual)
                proxima.content = ft.Column(
                    [texto(di("¿Qué mes toca?"), size=14, color=C.gris), meses_op[0].fila], spacing=8, tight=True
                )
                proxima.visible = True
            with contextlib.suppress(Exception):
                proxima.update()

        cada = Opciones([(n, di(que)) for n, que in CADA], f.cada if f else 1, pintar_proxima)
        pintar_proxima(cada.valor)

        def si():
            n = leer_nombre(nombre)
            vale, cents = leer_euros(cuanto)
            v = (dia.value or "").strip()
            bien = v.isdigit() and 1 <= int(v) <= 31
            error_en(dia, None if bien else di("Del 1 al 31"))
            if not (n and vale and bien):
                return False
            hoy = self.app.hoy()
            d.guardar_fijo(
                tipo,
                n,
                cents,
                int(v),
                cat.valor if gasto else None,
                hoy,
                f.id if f else None,
                cada=cada.valor,
                fase=meses_op[0].valor if meses_op[0] else 0,
            )
            d.poner_al_dia(hoy)
            self.app.refrescar()

        def borrar():
            confirmar(
                self.app.page, di("¿Quitar {que}?", que=f.nombre), di("Deja de apuntarse. Lo que ya se apuntó se queda."), di("Quitar"),
                lambda: (d.quitar_fijo(f.id), self.app.refrescar()),
            )  # fmt: skip

        cuerpo: list[ft.Control] = [
            nombre,
            cuanto,
            dia,
            texto(di("¿Cada cuánto?"), size=14, color=C.gris),
            cada.fila,
            proxima,
        ]
        if gasto:
            cuerpo += [texto(di("Categoría"), size=14, color=C.gris), cat.fila]
        if f:
            cuerpo.append(texto(di("Lo que ya está apuntado no cambia."), size=13, color=C.gris))
        if gasto:
            cabeza = di("Cambiar gasto fijo") if f else di("Nuevo gasto fijo")
        else:
            cabeza = di("Cambiar ingreso fijo") if f else di("Nuevo ingreso fijo")
        dialogo(
            self.app.page, cabeza, ft.Column(cuerpo, spacing=12, tight=True, scroll=ft.ScrollMode.AUTO), di("Guardar"), si,
            borrar=borrar if f else None,
        )  # fmt: skip
