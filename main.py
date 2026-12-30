"""CashFlet: arranque y navegación.

Cada pantalla es una clase con `build()`, que se pinta entera al llegar a ella o con `app.refrescar()`. Los controles se
crean en cada `build()`: Flet deja sin página a los que se reutilizan y su `update()` falla en silencio.
"""

from __future__ import annotations

import contextlib
import importlib.util
from datetime import date

import flet as ft

import flet_reconnect
import idioma
import meses
import turno
from datos import Datos, Movimiento
from idioma import di
from pantallas.ajustes import Ajustes
from pantallas.apuntar import Apuntar
from pantallas.bienvenida import Bienvenida
from pantallas.categorias import Categorias
from pantallas.cierre import Cierre
from pantallas.fijos import Fijos
from pantallas.gastos import Gastos
from pantallas.mes import Mes
from pantallas.metas import Metas
from theme import MARCO, C, aplicar, texto

flet_reconnect.apply()

#: La conexión con el PC solo va en la versión personal: al APK público no se le mete `sincro.py`.
CON_AGENTE = importlib.util.find_spec("sincro") is not None

_anterior: dict[str, Datos | None] = {"datos": None}

PESTANAS = (
    ("mes", "Mes", ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS),
    ("gastos", "Gastos", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG),
    ("metas", "Metas", ft.Icons.FLAG_OUTLINED, ft.Icons.FLAG),
    ("ajustes", "Ajustes", ft.Icons.TUNE_OUTLINED, ft.Icons.TUNE),
)
#: De dónde se cuelga cada pantalla de dentro: ahí se vuelve con Atrás.
MADRE = {"categorias": "ajustes", "fijos": "ajustes", "cierre": "mes"}


class App:
    def __init__(self, page: ft.Page, datos: Datos, hoy=date.today):
        self.page, self.datos, self.hoy = page, datos, hoy
        self.poner_idioma()
        self.mes: meses.Mes = datos.mes(hoy())
        self._dia = hoy()
        self.volver = "mes"
        self.sincro = None
        if CON_AGENTE:
            from sincro import Sincro

            self.sincro = Sincro(self)
        self.pantallas = {
            "mes": Mes(self),
            "gastos": Gastos(self),
            "metas": Metas(self),
            "ajustes": Ajustes(self),
            "categorias": Categorias(self),
            "fijos": Fijos(self),
            "cierre": Cierre(self),
            "apuntar": Apuntar(self),
            "bienvenida": Bienvenida(self),
        }
        self.actual = "mes" if datos.ajuste("empezado") else "bienvenida"
        self.zona = ft.Container(expand=True, padding=ft.padding.only(left=16, right=16, top=10))
        self.barra = ft.Container()

    def poner_idioma(self, cual: str | None = None):
        """El que se elige o, sin decir cuál, el guardado. Hay que repintar después."""
        if cual:
            self.datos.ajustar("idioma", cual)
        cual = idioma.poner(self.datos.ajuste("idioma", "es"))
        # Sin esto, el calendario de Flutter saldría en el idioma del móvil. En inglés, el británico: la semana, en lunes.
        suyo = ft.Locale("en", "GB") if cual == "en" else ft.Locale("es", "ES")
        self.page.locale_configuration = ft.LocaleConfiguration(
            supported_locales=[ft.Locale("es", "ES"), ft.Locale("en", "GB")], current_locale=suyo
        )

    # ── navegación ──
    def ir(self, nombre: str):
        self._cambio_de_dia()  # la app puede seguir abierta pasada la medianoche
        if nombre == "gastos" and self.actual != "gastos":
            self.pantallas["gastos"].cat = None
        self.actual = nombre
        p = self.pantallas[nombre]
        if hasattr(p, "al_mostrar"):
            p.al_mostrar()
        self.refrescar()

    def refrescar(self):
        p = self.pantallas[self.actual]
        try:
            self.zona.content = p.build()
        except Exception as exc:  # una pantalla rota no puede dejar la app en blanco
            flet_reconnect.record("build", f"{self.actual}: {exc!r}")
            self.zona.content = ft.Column(
                [
                    texto(di("Algo ha fallado en esta pantalla. Tus datos están a salvo.")),
                    texto(repr(exc)[:300], size=12),
                ]
            )
        self.barra.visible = self.actual not in ("apuntar", "bienvenida")
        self.barra.content = self._barra() if self.barra.visible else None
        vista = self.page.views[-1] if self.page.views else None
        if vista is not None:
            # En Mes (y al empezar), Atrás sale de la app; en las demás, vuelve.
            vista.can_pop = self.actual == "mes" or (
                self.actual == "bienvenida" and self.pantallas["bienvenida"].paso not in (1, 2)
            )
        self.page.update()
        if self.sincro:
            self.sincro.si_hace_falta()

    def atras(self) -> bool:
        """Un paso atrás. False si ya no hay adónde volver."""
        p = self.pantallas[self.actual]
        if hasattr(p, "atras"):
            return p.atras()
        if self.actual == "mes":
            return False
        self.ir(self.volver if self.actual == "apuntar" else MADRE.get(self.actual, "mes"))
        return True

    # ── meses ──
    @property
    def en_mes_actual(self) -> bool:
        return self.mes.contiene(self.hoy())

    def mover_mes(self, n: int):
        self.mes = meses.vecino(self.mes, n)
        self.refrescar()

    def volver_a_hoy(self):
        self.mes = self.datos.mes(self.hoy())

    def al_volver(self):
        if self.sincro:
            self.sincro.lanzar()
        # En la bienvenida, repintar borraría lo que se está escribiendo.
        if self._cambio_de_dia() and self.actual != "bienvenida":
            self.refrescar()

    def al_girar(self, _=None):
        if self.actual == "apuntar":
            self.refrescar()

    def _cambio_de_dia(self) -> bool:
        """La app vuelve a primer plano: si ha cambiado el día, llegan los fijos y quizá el mes nuevo."""
        if self.hoy() != self._dia:
            ayer = self._dia
            self._dia = self.hoy()
            self.datos.poner_al_dia(self._dia)
            self.volver_a_hoy()  # otro día, el mes de ahora: uno viejo se confundiría con este
            ap = self.pantallas["apuntar"]
            if ap.mov is None and ap.fecha == ayer:
                ap.fecha = self._dia
            return True
        return False

    # ── apuntar ──
    def apuntar(self, tipo: str = "gasto"):
        self.pantallas["apuntar"].nuevo(tipo)
        self.volver = self.actual
        self.ir("apuntar")

    def abrir(self, m: Movimiento):
        """Toca un apunte: se corrige. Los de una meta se mueven desde Metas."""
        if m.tipo == "ahorro":
            self.ir("metas")
            return
        self.pantallas["apuntar"].editar(m)
        self.volver = "gastos"
        self.actual = "apuntar"
        self.refrescar()

    def volver_de_apuntar(self, fecha: date | None):
        """Se guardó algo: se vuelve adonde estabas, en el mes de ese apunte."""
        if fecha is not None:
            self.mes = self.datos.mes(fecha)
        destino = self.volver if self.volver in ("mes", "gastos") else "mes"
        filtro = self.pantallas["gastos"].cat
        self.ir(destino)
        if destino == "gastos" and filtro is not None:
            self.pantallas["gastos"].cat = filtro
            self.refrescar()

    def ver_categoria(self, cid: int):
        self.ir("gastos")
        self.pantallas["gastos"].cat = cid
        self.refrescar()

    # ── barra de abajo ──
    def _barra(self) -> ft.Control:
        activa = MADRE.get(self.actual, self.actual)

        def pestana(clave, nombre, icono, icono_si):
            si = clave == activa
            return ft.Container(
                ft.Column(
                    [
                        ft.Icon(icono_si if si else icono, size=24, color=C.verde if si else C.tinta2),
                        texto(di(nombre), size=12, color=C.verde if si else C.tinta2),
                    ],
                    spacing=1,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                expand=True,
                height=56,
                border_radius=12,
                bgcolor=C.verde_suave if si else None,
                on_click=lambda _: self.ir(clave),
                ink=True,
            )

        mas = ft.Container(
            ft.Icon(ft.Icons.ADD_ROUNDED, size=34, color=C.blanco),
            width=64,
            height=56,
            bgcolor=C.verde,
            border=ft.border.all(MARCO, C.tinta),
            border_radius=16,
            alignment=ft.alignment.center,
            on_click=lambda _: self.apuntar(),
            tooltip=di("Apuntar un gasto"),
            ink=True,
        )
        hijos = [pestana(*x) for x in PESTANAS]
        hijos.insert(2, mas)
        return ft.Container(
            ft.Row(hijos, spacing=6),
            padding=ft.padding.symmetric(horizontal=10, vertical=8),
            bgcolor=C.hoja,
            border=ft.border.only(top=ft.BorderSide(MARCO, C.tinta)),
        )


def main(page: ft.Page):
    page.title = "CashFlet"
    page.padding = 0
    page.window.width, page.window.height = 420, 880
    aplicar(page)
    turno.en_fila(page)

    datos = Datos()
    viejo, _anterior["datos"] = _anterior["datos"], datos
    if viejo is not None:  # Android ha recreado la app en el mismo proceso
        with contextlib.suppress(Exception):
            viejo.cerrar()
    app = App(page, datos)
    datos.poner_al_dia(app.hoy())

    def al_cambiar_estado(e):
        if str(getattr(e, "state", "")).rsplit(".", 1)[-1].upper() == "RESUME":
            app.al_volver()

    page.on_app_lifecycle_state_change = al_cambiar_estado

    page.on_resized = app.al_girar
    vista = page.views[0]

    def al_pulsar_atras(_):
        vista.confirm_pop(False)
        app.atras()

    vista.on_confirm_pop = al_pulsar_atras
    page.add(ft.SafeArea(ft.Column([app.zona, app.barra], spacing=0, expand=True), expand=True))
    app.refrescar()


if __name__ == "__main__":
    ft.app(main, assets_dir="assets")
