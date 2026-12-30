"""La primera vez: cuánto entra, en qué se va y qué se paga solo. Todo se puede cambiar después."""

from __future__ import annotations

import flet as ft

from bote import en_base64
from iconos import SUGERIDAS
from idioma import IDIOMAS, actual, di
from meses import corta
from pantallas.comun import (
    Opciones,
    aviso,
    boton,
    campo,
    campo_euros,
    dibujo,
    error_en,
    hoja,
    leer_euros,
)
from theme import RADIO, C, texto, titulo


class Bienvenida:
    def __init__(self, app):
        self.app = app
        self.paso = 0
        self.sueldo: int | None = None
        self.dia = "1"
        self.marcadas = {n for n, _, si in SUGERIDAS if si}
        self.topes: dict[str, str] = {}
        self.ya = ""

    def build(self) -> ft.Control:
        return (self._hola, self._entra, self._sale, self._fijos)[self.paso]()

    def atras(self) -> bool:
        # Del último paso no se vuelve: las categorías ya están creadas.
        if self.paso in (1, 2):
            self._ir(self.paso - 1)
            return True
        return False

    def _ir(self, n: int):
        self.paso = n
        self.app.refrescar()

    def _pagina(self, cuerpo: list[ft.Control], *botones: ft.Control) -> ft.Control:
        puntos = ft.Row(
            [ft.Container(width=26 if i == self.paso else 10, height=10, border_radius=9, bgcolor=C.verde if i <= self.paso else C.borde) for i in range(4)],
            spacing=6,
        )  # fmt: skip
        return ft.Column([puntos, hoja(*cuerpo), *botones, ft.Container(height=8)], spacing=12, expand=True)

    def _hola(self) -> ft.Control:
        return self._pagina(
            [
                Opciones(list(IDIOMAS), actual(), self._idioma).fila,
                ft.Container(ft.Image(src_base64=en_base64(0.72), width=150, height=175), alignment=ft.alignment.center, padding=ft.padding.only(top=12)),
                titulo(di("¿Cuánto te queda este mes?"), size=32),
                texto(di("CashFlet te lo dice de un vistazo. Apuntas un gasto en tres toques y el bote baja."), size=17, color=C.tinta2),
                texto(di("Sin cuenta, sin anuncios y sin internet. No envía nada a nadie."), size=17, color=C.tinta2),
            ],
            boton(di("Empezar"), lambda _: self._ir(1)),
            boton(di("Ya tengo una copia"), self.app.pantallas["ajustes"]._pedir_copia, tipo="hueco"),
        )  # fmt: skip

    def _idioma(self, cual: str):
        self.app.poner_idioma(cual)
        self.app.refrescar()

    def _entra(self) -> ft.Control:
        cuanto = campo_euros(di("Cada mes entran"), self.sueldo)
        dia = campo(di("¿Qué día lo cobras?"), self.dia, numero=True, max_length=2)

        def seguir(_):
            vale, cents = leer_euros(cuanto)
            v = (dia.value or "").strip()
            bien = v.isdigit() and 1 <= int(v) <= 31
            error_en(dia, None if bien else di("Del 1 al 31"))
            if vale and bien:
                self.sueldo, self.dia = cents, str(int(v))
                self._ir(2)

        def sin_sueldo(_):
            self.sueldo = None
            self._ir(2)

        return self._pagina(
            [
                titulo(di("¿Cuánto entra al mes?"), size=28),
                texto(
                    di("Tu sueldo o lo que cobres siempre. Si tienes más ingresos, los añades después."), color=C.tinta2
                ),
                cuanto,
                dia,
                texto(
                    di("Tu mes empezará ese día, para ir de nómina a nómina. Se cambia en Ajustes."),
                    size=14,
                    color=C.gris,
                ),
            ],
            boton(di("Seguir"), seguir),
            boton(di("No cobro lo mismo cada mes"), sin_sueldo, tipo="hueco"),
        )

    def _sale(self) -> ft.Control:
        campos: dict[str, ft.TextField] = {}

        def recordar():
            self.topes.update({n: c.value or "" for n, c in campos.items()})

        def tocar(n: str):
            recordar()
            self.marcadas ^= {n}
            self.app.refrescar()

        filas: list[ft.Control] = []
        for nombre, icono, _ in SUGERIDAS:
            si = nombre in self.marcadas
            fila: list[ft.Control] = [
                ft.Container(
                    ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.CHECK_BOX if si else ft.Icons.CHECK_BOX_OUTLINE_BLANK,
                                color=C.verde if si else C.gris,
                            ),
                            dibujo(icono, 36),
                            texto(di(nombre), size=15, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                        spacing=8,
                    ),
                    expand=True,
                    on_click=lambda _, n=nombre: tocar(n),
                    ink=True,
                    border_radius=RADIO,
                    padding=ft.padding.symmetric(vertical=6),
                )
            ]
            if si:
                campos[nombre] = campo_euros(di("Tope"), None, coma=False, width=124, dense=True)
                campos[nombre].value = self.topes.get(nombre, "")
                fila.append(campos[nombre])
            filas.append(ft.Row(fila, spacing=8))

        def seguir(_):
            recordar()
            leidos = {n: leer_euros(c, vacio_vale=True) for n, c in campos.items()}
            if not leidos:
                aviso(self.app.page, di("Elige al menos una categoría."), tipo="info")
            elif all(vale for vale, _ in leidos.values()):
                self._crear({n: cents for n, (_, cents) in leidos.items()})

        return self._pagina(
            [
                titulo(di("¿En qué se te va?"), size=28),
                texto(
                    di("Marca las tuyas. El tope es lo que quieres gastar como mucho al mes; puedes dejarlo vacío."),
                    color=C.tinta2,
                ),
                *filas,
            ],
            boton(di("Seguir"), seguir),
        )

    def _crear(self, topes: dict[str, int | None]):
        d, hoy = self.app.datos, self.app.hoy()
        with d.escribir():
            if self.sueldo:
                # Del 29 en adelante no existe en todos los meses: el mes empieza el 28.
                d.ajustar("inicio", str(min(28, int(self.dia))))
            for nombre, icono, _ in SUGERIDAS:
                if nombre in topes:
                    d.guardar_categoria(di(nombre), icono, topes[nombre], hoy)
            if self.sueldo:
                d.guardar_fijo("ingreso", di("Sueldo"), self.sueldo, int(self.dia), None, hoy)
            d.poner_al_dia(hoy)
            d.ajustar("empezado", "1")
        self.app.volver_a_hoy()
        self._ir(3)

    def _fijos(self) -> ft.Control:
        fijos = self.app.pantallas["fijos"]
        ya = campo_euros(di("Sin contar lo fijo (opcional)"), None)
        ya.value = self.ya
        ya.on_change = lambda _: setattr(self, "ya", ya.value or "")

        def listo(_):
            vale, cents = leer_euros(ya, vacio_vale=True)
            if not vale:
                return
            if cents:
                d, hoy = self.app.datos, self.app.hoy()
                with d.escribir():
                    cid = d.guardar_categoria(di("Antes de empezar"), "otros", None, hoy)
                    d.apuntar("gasto", cents, hoy, categoria_id=cid)
                    d.quitar_categoria(cid)  # con un gasto dentro se archiva: solo se ve este mes
            self.ya = ""
            self.app.ir("mes")

        return self._pagina(
            [
                titulo(di("¿Qué se paga cada mes?"), size=28),
                texto(
                    di("Alquiler, luz, gimnasio… Se apuntan solos y se descuentan desde el primer día."), color=C.tinta2
                ),
                *fijos.lista([f for f in self.app.datos.fijos() if f.tipo == "gasto"]),
                boton(
                    di("Añadir un gasto fijo"), lambda _: fijos.formulario("gasto"), icono=ft.Icons.ADD, tipo="hueco"
                ),
                titulo(di("¿Cuánto llevas gastado este mes?"), size=20),
                texto(
                    di("Desde el {dia}. Más o menos, para empezar bien la cuenta.", dia=corta(self.app.mes.ini)),
                    color=C.tinta2,
                ),
                ya,
            ],
            boton(di("Listo"), listo),
        )
