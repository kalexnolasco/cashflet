"""Metas: guardar un poco cada mes para algo."""

from __future__ import annotations

import math

import flet as ft

from cuentas import ahorro_pendiente, aportado_en
from datos import Meta
from dinero import euros
from idioma import di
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
    vacio,
)
from theme import C, barra, boton_icono, cifra, tarjeta, texto


class Metas:
    def __init__(self, app):
        self.app = app

    def build(self) -> ft.Control:
        metas = self.app.datos.metas()
        nueva = boton(
            di("Nueva meta"), lambda _: self._formulario(None), icono=ft.Icons.ADD, tipo="hueco" if metas else "verde"
        )
        if not metas:
            return hoja(
                cabecera(di("Metas")),
                vacio("viaje", di("¿Para qué ahorras?"), di("Un viaje, un móvil, un colchón. Pon cuánto quieres guardar al mes y se aparta solo de lo que puedes gastar."), nueva),
            )  # fmt: skip
        dado = aportado_en(self.app.datos, self.app.datos.mes(self.app.hoy()))
        return hoja(cabecera(di("Metas")), *[self._meta(m, dado) for m in metas], nueva)

    def _meta(self, m: Meta, dado: dict[int, int]) -> ft.Control:
        toca = ahorro_pendiente([m], dado)
        if not m.falta:
            pie = di("¡Conseguido!")
        elif m.mensual:
            n = math.ceil(m.falta / m.mensual)
            pie = di(
                "Faltan {x}: 1 mes a {y}." if n == 1 else "Faltan {x}: {n} meses a {y}.",
                x=euros(m.falta, corto=True), n=n, y=euros(m.mensual, corto=True),
            )  # fmt: skip
        else:
            pie = di("Faltan {x}.", x=euros(m.falta, corto=True))
        botones: list[ft.Control] = []
        if toca:
            botones.append(
                boton(
                    di("Guardar {x}", x=euros(toca, corto=True)), lambda _: self._mover(m, toca), expand=True, alto=46
                )
            )
        elif m.falta:
            botones.append(boton(di("Guardar"), lambda _: self._pedir(m, 1), expand=True, alto=46, tipo="hueco"))
        if toca:
            botones.append(boton_icono(ft.Icons.EDIT, lambda _: self._pedir(m, 1), ayuda=di("Guardar otra cantidad")))
        if m.guardado > 0:
            botones.append(boton_icono(ft.Icons.REMOVE, lambda _: self._pedir(m, -1), ayuda=di("Sacar dinero")))
        return tarjeta(
            ft.Column(
                [
                    ft.Row(
                        [
                            dibujo(m.icono),
                            ft.Column(
                                [
                                    texto(m.nombre, size=17, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Row(
                                        [
                                            cifra(euros(m.guardado, corto=True), size=14),
                                            texto(di("de {x}", x=euros(m.objetivo, corto=True)), size=14, color=C.gris),
                                        ],
                                        spacing=6,
                                    ),
                                ],
                                spacing=0,
                                expand=True,
                            ),
                            boton_icono(
                                ft.Icons.MORE_HORIZ, lambda _: self._formulario(m), ayuda=di("Cambiar la meta")
                            ),
                        ],
                        spacing=12,
                    ),
                    barra(m.guardado / m.objetivo, C.verde),
                    texto(pie, size=14, color=C.tinta2 if m.falta else C.verde),
                    *([ft.Row(botones, spacing=8)] if botones else []),
                ],
                spacing=10,
                tight=True,
            )
        )

    def _mover(self, m: Meta, cents: int):
        self.app.datos.apuntar("ahorro", cents, self.app.hoy(), meta_id=m.id)
        self.app.refrescar()
        if cents > 0:
            aviso(self.app.page, di("{x} para {meta}.", x=euros(cents, corto=True), meta=m.nombre))
        else:
            aviso(self.app.page, di("{x} vuelven a estar disponibles.", x=euros(-cents, corto=True)))

    def _pedir(self, m: Meta, signo: int):
        c = campo_euros(di("Cantidad"), autofocus=True)

        def si():
            vale, cents = leer_euros(c)
            if not vale:
                return False
            if signo < 0 and cents > m.guardado:
                error_en(c, di("Solo hay {x}", x=euros(m.guardado)))
                return False
            self._mover(m, signo * cents)

        dialogo(
            self.app.page,
            di("¿Cuánto guardas?") if signo > 0 else di("¿Cuánto sacas?"),
            c,
            di("Guardar") if signo > 0 else di("Sacar"),
            si,
        )

    def _formulario(self, m: Meta | None):
        nombre = campo(di("Nombre"), m.nombre if m else "", max_length=40)
        objetivo = campo_euros(di("¿Cuánto necesitas?"), m.objetivo if m else None)
        mensual = campo_euros(di("¿Cuánto al mes? (opcional)"), (m.mensual or None) if m else None)
        icono = ElegirIcono(m.icono if m else "ahorro")

        def si():
            n = leer_nombre(nombre)
            ok1, obj = leer_euros(objetivo)
            ok2, men = leer_euros(mensual, vacio_vale=True)
            if not (n and ok1 and ok2):
                return False
            self.app.datos.guardar_meta(n, icono.clave, obj, men or 0, m.id if m else None)
            self.app.refrescar()

        def borrar():
            confirmar(
                self.app.page, di("¿Quitar esta meta?"),
                di("Lo guardado ({x}) vuelve a estar disponible en los meses en que lo apartaste.", x=euros(m.guardado, corto=True)),
                di("Quitar"), lambda: (self.app.datos.quitar_meta(m.id), self.app.refrescar()),
            )  # fmt: skip

        cuerpo = ft.Column([nombre, objetivo, mensual, icono.fila], spacing=12, tight=True, scroll=ft.ScrollMode.AUTO)
        dialogo(
            self.app.page,
            di("Cambiar meta") if m else di("Nueva meta"),
            cuerpo,
            di("Guardar"),
            si,
            borrar=borrar if m else None,
        )
