"""Cada mes: el sueldo, el alquiler, la luz… Se apuntan solos el día que toca."""

from __future__ import annotations

import flet as ft

from datos import Fijo
from dinero import euros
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


class Fijos:
    def __init__(self, app):
        self.app = app

    def build(self) -> ft.Control:
        fijos = self.app.datos.fijos()
        piezas: list[ft.Control] = [
            cabecera("Cada mes", self.app.atras),
            texto(
                "Se apuntan solos el día que toca. Los que faltan ya están descontados de lo que te queda.",
                color=C.tinta2,
            ),
        ]
        piezas += self.lista(fijos)
        return hoja(*piezas, *self.botones())

    def botones(self) -> list[ft.Control]:
        return [
            boton("Añadir un gasto", lambda _: self.formulario("gasto"), icono=ft.Icons.ADD, tipo="hueco"),
            boton("Añadir un ingreso", lambda _: self.formulario("ingreso"), icono=ft.Icons.ADD, tipo="hueco"),
        ]

    def lista(self, fijos: list[Fijo]) -> list[ft.Control]:
        out: list[ft.Control] = []
        for tipo, nombre in (("ingreso", "Entra"), ("gasto", "Sale")):
            suyos = [f for f in fijos if f.tipo == tipo]
            if suyos:
                total = euros(sum(f.cents for f in suyos), corto=True)
                out.append(ft.Row([titulo(nombre, size=18, expand=True), cifra(total, size=14)]))
                out += [self._fila(f) for f in suyos]
        return out

    def _fila(self, f: Fijo) -> ft.Control:
        c = self.app.datos.categoria(f.categoria_id)
        sub = f"Día {f.dia}" + (f" · {c.nombre}" if c else "")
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
            aviso(self.app.page, "Antes crea una categoría.", tipo="info")
            return
        nombre = campo("Nombre", f.nombre if f else ("" if gasto else "Sueldo"), max_length=40)
        cuanto = campo_euros("Cantidad", f.cents if f else None)
        dia = campo("Día del mes", str(f.dia) if f else "1", numero=True, max_length=2)
        cat = Opciones([(c.id, c.nombre) for c in cats], f.categoria_id if f else (cats[0].id if cats else None))

        def si():
            n = leer_nombre(nombre)
            vale, cents = leer_euros(cuanto)
            v = (dia.value or "").strip()
            bien = v.isdigit() and 1 <= int(v) <= 31
            error_en(dia, None if bien else "Del 1 al 31")
            if not (n and vale and bien):
                return False
            hoy = self.app.hoy()
            d.guardar_fijo(tipo, n, cents, int(v), cat.valor if gasto else None, hoy, f.id if f else None)
            d.poner_al_dia(hoy)
            self.app.refrescar()

        def borrar():
            confirmar(
                self.app.page, f"¿Quitar {f.nombre}?", "Deja de apuntarse. Lo que ya se apuntó se queda.", "Quitar",
                lambda: (d.quitar_fijo(f.id), self.app.refrescar()),
            )  # fmt: skip

        cuerpo: list[ft.Control] = [nombre, cuanto, dia]
        if gasto:
            cuerpo += [texto("Categoría", size=14, color=C.gris), cat.fila]
        if f:
            cuerpo.append(texto("Lo que ya está apuntado no cambia.", size=13, color=C.gris))
        cabeza = ("Cambiar" if f else "Nuevo") + (" gasto fijo" if gasto else " ingreso fijo")
        dialogo(
            self.app.page, cabeza, ft.Column(cuerpo, spacing=12, tight=True, scroll=ft.ScrollMode.AUTO), "Guardar", si,
            borrar=borrar if f else None,
        )  # fmt: skip
