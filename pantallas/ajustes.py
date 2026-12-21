"""Ajustes: categorías, lo de cada mes, cuándo empieza el mes y la copia de seguridad."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import flet as ft

import copia
from meses import INICIO_MAXIMO, mes_de
from pantallas.comun import aviso, cabecera, campo, confirmar, dialogo, error_en, escribir, hoja
from theme import C, tarjeta, texto, titulo

VERSION = "1.2.0"
#: La dirección de GitHub Pages vale siempre: con el dominio propio puesto, lleva a él.
WEB = "https://kalexnolasco.github.io/cashflet/"
CODIGO = "https://github.com/kalexnolasco/cashflet"


class Ajustes:
    def __init__(self, app):
        self.app = app
        self._abrir = ft.FilePicker(on_result=self._elegido)
        self._puesto = False

    def al_mostrar(self):
        if not self._puesto:
            self.app.page.overlay.append(self._abrir)
            self._puesto = True

    def build(self) -> ft.Control:
        d = self.app.datos
        inicio = d.inicio
        n = len(d.fijos())
        return hoja(
            cabecera("Ajustes"),
            self._grupo(
                (
                    ft.Icons.CATEGORY_ROUNDED,
                    "Categorías",
                    f"{len(d.categorias())} categorías y sus topes",
                    lambda _: self.app.ir("categorias"),
                ),
                (
                    ft.Icons.EVENT_REPEAT_ROUNDED,
                    "Fijos",
                    f"{n} {'cosa que se apunta sola' if n == 1 else 'cosas que se apuntan solas'}"
                    if n
                    else "Sueldo, alquiler, luz…",
                    lambda _: self.app.ir("fijos"),
                ),
                (ft.Icons.TODAY_ROUNDED, "Tu mes empieza", f"El día {inicio}", self._pedir_inicio),
            ),  # fmt: skip
            titulo("Tus datos", size=18),
            self._grupo(
                (ft.Icons.DOWNLOAD_ROUNDED, "Guardar copia", "Un archivo con todo, en Descargas", self._guardar),
                (
                    ft.Icons.RESTORE_ROUNDED,
                    "Restaurar copia",
                    "Para volver atrás o cambiar de móvil",
                    self._pedir_copia,
                ),
                (ft.Icons.TABLE_CHART_ROUNDED, "Hoja de cálculo", "Todos los apuntes en CSV, en Descargas", self._hoja),
            ),
            *([self._grupo(self.app.sincro.fila())] if self.app.sincro else []),
            texto(
                "Esta es tu versión personal: solo habla con tu ordenador, y solo si la conectas."
                if self.app.sincro
                else "La app no tiene permiso para usar internet: no envía nada. Guarda una copia de vez en cuando, por si pierdes el móvil.",
                size=14,
                color=C.tinta2,
            ),
            self._grupo(
                (
                    ft.Icons.PUBLIC_ROUNDED,
                    "La web",
                    "Qué hace y cómo se instala",
                    lambda _: self.app.page.launch_url(WEB),
                ),
                (
                    ft.Icons.CODE_ROUNDED,
                    "Código abierto",
                    "Gratis y libre (MIT)",
                    lambda _: self.app.page.launch_url(CODIGO),
                ),
            ),
            texto(f"CashFlet {VERSION}", size=13, color=C.gris, text_align=ft.TextAlign.CENTER),
        )

    def _grupo(self, *filas) -> ft.Control:
        hijos: list[ft.Control] = []
        for icono, t, sub, al_tocar in filas:
            if hijos:
                hijos.append(ft.Container(height=1, bgcolor=C.borde))
            hijos.append(
                ft.Container(
                    ft.Row(
                        [
                            ft.Icon(icono, size=24, color=C.verde),
                            ft.Column([texto(t, size=16), texto(sub, size=13, color=C.gris)], spacing=0, expand=True),
                            ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22, color=C.tinta),
                        ],
                        spacing=14,
                    ),
                    padding=ft.padding.symmetric(vertical=12, horizontal=14),
                    on_click=al_tocar,
                    ink=True,
                )
            )
        return tarjeta(ft.Column(hijos, spacing=0, tight=True), padding=0)

    def _pedir_inicio(self, _=None):
        c = campo("Día", str(self.app.datos.inicio), numero=True, max_length=2)

        def si():
            v = (c.value or "").strip()
            if not (v.isdigit() and 1 <= int(v) <= INICIO_MAXIMO):
                error_en(c, f"Del 1 al {INICIO_MAXIMO}")
                return False
            self.app.datos.ajustar("inicio", v)
            self.app.volver_a_hoy()
            self.app.refrescar()
            aviso(self.app.page, f"Este mes va del {mes_de(self.app.hoy(), int(v)).rango.replace(' – ', ' al ')}.")

        cuerpo = ft.Column(
            [texto("Si cobras el 28, pon 28: tu mes irá de nómina a nómina.", color=C.tinta2), c],
            spacing=12,
            tight=True,
        )
        dialogo(self.app.page, "¿Qué día empieza tu mes?", cuerpo, "Guardar", si)

    # ── copia ──
    def _guardar(self, _=None):
        escribir(
            self.app.page,
            f"cashflet-copia-{datetime.now():%Y%m%d-%H%M%S}.json",
            copia.exportar(self.app.datos),
            "la copia",
        )

    def _hoja(self, _=None):
        escribir(
            self.app.page, f"cashflet-apuntes-{datetime.now():%Y%m%d-%H%M%S}.csv", copia.hoja(self.app.datos), "la hoja"
        )

    def _pedir_copia(self, _=None):
        self.al_mostrar()  # también se llega desde la bienvenida
        self.app.page.update()
        self._abrir.pick_files(dialog_title="Elige tu copia", allow_multiple=False, file_type=ft.FilePickerFileType.ANY)

    def _elegido(self, e: ft.FilePickerResultEvent):
        if not e.files or not e.files[0].path:
            return
        try:
            d = copia.abrir(Path(e.files[0].path).read_bytes())
        except (copia.CopiaMala, OSError) as exc:
            aviso(
                self.app.page,
                str(exc) if isinstance(exc, copia.CopiaMala) else "No se pudo leer el archivo.",
                tipo="error",
            )
            return

        def si():
            try:
                copia.restaurar(self.app.datos, d)
            except copia.CopiaMala as exc:
                aviso(self.app.page, str(exc), tipo="error")
                return
            self.app.datos.ajustar("empezado", "1")
            self.app.datos.poner_al_dia(self.app.hoy())
            self.app.volver_a_hoy()
            self.app.ir("mes")
            aviso(self.app.page, "Copia restaurada.")

        confirmar(
            self.app.page, "¿Restaurar esta copia?",
            f"Tiene {len(d['movimientos'])} apuntes. Sustituye todo lo que hay ahora en la app.", "Restaurar", si,
        )  # fmt: skip
