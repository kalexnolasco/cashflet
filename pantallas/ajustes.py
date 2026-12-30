"""Ajustes: categorías, lo de cada mes, cuándo empieza el mes y la copia de seguridad."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import flet as ft

import copia
from idioma import IDIOMAS, actual, di
from meses import INICIO_MAXIMO, corta, mes_de
from pantallas.comun import Opciones, aviso, cabecera, campo, confirmar, dialogo, error_en, escribir, hoja
from theme import C, tarjeta, texto, titulo

VERSION = "1.3.0"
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
            cabecera(di("Ajustes")),
            self._grupo(
                (
                    ft.Icons.CATEGORY_ROUNDED,
                    di("Categorías"),
                    di("{n} categorías y sus topes", n=len(d.categorias())),
                    lambda _: self.app.ir("categorias"),
                ),
                (
                    ft.Icons.EVENT_REPEAT_ROUNDED,
                    di("Fijos"),
                    di("1 cosa que se apunta sola" if n == 1 else "{n} cosas que se apuntan solas", n=n)
                    if n
                    else di("Sueldo, alquiler, luz…"),
                    lambda _: self.app.ir("fijos"),
                ),
                (ft.Icons.TODAY_ROUNDED, di("Tu mes empieza"), di("El día {n}", n=inicio), self._pedir_inicio),
                # Con las dos palabras, para encontrarlo aunque esté en el otro idioma.
                (ft.Icons.TRANSLATE_ROUNDED, "Idioma · Language", dict(IDIOMAS)[actual()], self._pedir_idioma),
            ),  # fmt: skip
            titulo(di("Tus datos"), size=18),
            self._grupo(
                (
                    ft.Icons.DOWNLOAD_ROUNDED,
                    di("Guardar copia"),
                    di("Un archivo con todo, en Descargas"),
                    self._guardar,
                ),
                (
                    ft.Icons.RESTORE_ROUNDED,
                    di("Restaurar copia"),
                    di("Para volver atrás o cambiar de móvil"),
                    self._pedir_copia,
                ),
                (
                    ft.Icons.TABLE_CHART_ROUNDED,
                    di("Hoja de cálculo"),
                    di("Todos los apuntes en CSV, en Descargas"),
                    self._hoja,
                ),
            ),
            *([self._grupo(self.app.sincro.fila())] if self.app.sincro else []),
            texto(
                di("Esta es tu versión personal: solo habla con tu ordenador, y solo si la conectas.")
                if self.app.sincro
                else di(
                    "La app no tiene permiso para usar internet: no envía nada. Guarda una copia de vez en cuando, por si pierdes el móvil."
                ),
                size=14,
                color=C.tinta2,
            ),
            self._grupo(
                (
                    ft.Icons.PUBLIC_ROUNDED,
                    di("La web"),
                    di("Qué hace y cómo se instala"),
                    lambda _: self.app.page.launch_url(WEB),
                ),
                (
                    ft.Icons.CODE_ROUNDED,
                    di("Código abierto"),
                    di("Gratis y libre (MIT)"),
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

    def _pedir_idioma(self, _=None):
        cual = Opciones(list(IDIOMAS), actual())

        def si():
            self.app.poner_idioma(cual.valor)
            self.app.refrescar()

        cuerpo = ft.Column(
            [cual.fila, texto(di("Tus categorías y notas se quedan como las escribiste."), color=C.tinta2)],
            spacing=12,
            tight=True,
        )
        dialogo(self.app.page, di("Idioma"), cuerpo, di("Guardar"), si)

    def _pedir_inicio(self, _=None):
        c = campo(di("Día"), str(self.app.datos.inicio), numero=True, max_length=2)

        def si():
            v = (c.value or "").strip()
            if not (v.isdigit() and 1 <= int(v) <= INICIO_MAXIMO):
                error_en(c, di("Del 1 al {n}", n=INICIO_MAXIMO))
                return False
            self.app.datos.ajustar("inicio", v)
            self.app.volver_a_hoy()
            self.app.refrescar()
            m = mes_de(self.app.hoy(), int(v))
            aviso(self.app.page, di("Este mes va del {a} al {b}.", a=corta(m.ini), b=corta(m.fin)))

        cuerpo = ft.Column(
            [texto(di("Si cobras el 28, pon 28: tu mes irá de nómina a nómina."), color=C.tinta2), c],
            spacing=12,
            tight=True,
        )
        dialogo(self.app.page, di("¿Qué día empieza tu mes?"), cuerpo, di("Guardar"), si)

    # ── copia ──
    def _guardar(self, _=None):
        escribir(
            self.app.page,
            f"cashflet-copia-{datetime.now():%Y%m%d-%H%M%S}.json",
            copia.exportar(self.app.datos),
            di("la copia"),
        )

    def _hoja(self, _=None):
        escribir(
            self.app.page,
            f"cashflet-apuntes-{datetime.now():%Y%m%d-%H%M%S}.csv",
            copia.hoja(self.app.datos),
            di("la hoja"),
        )

    def _pedir_copia(self, _=None):
        self.al_mostrar()  # también se llega desde la bienvenida
        self.app.page.update()
        self._abrir.pick_files(
            dialog_title=di("Elige tu copia"), allow_multiple=False, file_type=ft.FilePickerFileType.ANY
        )

    def _elegido(self, e: ft.FilePickerResultEvent):
        if not e.files or not e.files[0].path:
            return
        try:
            d = copia.abrir(Path(e.files[0].path).read_bytes())
        except (copia.CopiaMala, OSError) as exc:
            aviso(
                self.app.page,
                str(exc) if isinstance(exc, copia.CopiaMala) else di("No se pudo leer el archivo."),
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
            # Las copias de antes de la 1.3.0 no lo dicen: se queda el que se está usando.
            self.app.poner_idioma(self.app.datos.ajuste("idioma") or actual())
            self.app.datos.poner_al_dia(self.app.hoy())
            self.app.volver_a_hoy()
            self.app.ir("mes")
            aviso(self.app.page, di("Copia restaurada."))

        confirmar(
            self.app.page, di("¿Restaurar esta copia?"),
            di("Tiene {n} apuntes. Sustituye todo lo que hay ahora en la app.", n=len(d["movimientos"])), di("Restaurar"), si,
        )  # fmt: skip
