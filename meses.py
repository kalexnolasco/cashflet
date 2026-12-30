"""El mes de cada uno: puede empezar el día 1 o el día que cobras.

Un mes se nombra por su primer día y dura hasta la víspera del siguiente. Con inicio el 28, el del 28 de noviembre llega
hasta el 27 de diciembre y se llama «diciembre», que es el mes que se vive con ese sueldo.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from idioma import actual, di

NOMBRES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
NOMBRES_EN = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
DIAS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

#: Hasta el 28, para que el día exista en todos los meses.
INICIO_MAXIMO = 28


def nombre_mes(m: int) -> str:
    """El mes, del 1 al 12, en el idioma de la app."""
    return (NOMBRES_EN if actual() == "en" else NOMBRES)[m - 1]


def dia_en(anio: int, mes: int, dia: int) -> date:
    """Ese día de ese mes, o el último si no llega: el 31 de febrero es el 28."""
    return date(anio, mes, min(dia, calendar.monthrange(anio, mes)[1]))


def mover(anio: int, mes: int, n: int) -> tuple[int, int]:
    total = anio * 12 + mes - 1 + n
    return total // 12, total % 12 + 1


@dataclass(frozen=True)
class Mes:
    ini: date
    fin: date  # incluido

    @property
    def clave(self) -> str:
        return self.ini.isoformat()

    @property
    def _nombre(self) -> tuple[int, int]:
        """(año, mes) por el que se le llama: el que ocupa más días."""
        medio = self.ini + (self.fin - self.ini) / 2
        return medio.year, medio.month

    @property
    def nombre(self) -> str:
        return nombre_mes(self._nombre[1])

    @property
    def anio(self) -> int:
        return self._nombre[0]

    @property
    def natural(self) -> bool:
        return self.ini.day == 1

    @property
    def rango(self) -> str:
        return f"{corta(self.ini)} – {corta(self.fin)}"

    def contiene(self, d: date) -> bool:
        return self.ini <= d <= self.fin

    def dias_que_quedan(self, hoy: date) -> int:
        """Contando hoy. Cero si el mes ya pasó; todos si aún no ha empezado."""
        return max(0, (self.fin - max(hoy, self.ini)).days + 1)


def mes_de(d: date, inicio: int = 1) -> Mes:
    inicio = max(1, min(INICIO_MAXIMO, inicio))
    anio, mes = (d.year, d.month) if d.day >= inicio else mover(d.year, d.month, -1)
    ini = date(anio, mes, inicio)
    return Mes(ini, date(*mover(anio, mes, 1), inicio) - timedelta(days=1))


def vecino(m: Mes, n: int) -> Mes:
    return mes_de(date(*mover(m.ini.year, m.ini.month, n), m.ini.day), m.ini.day)


def corta(d: date) -> str:
    """«21 dic»."""
    return f"{d.day} {nombre_mes(d.month)[:3]}"


def larga(d: date, hoy: date) -> str:
    """«Hoy», «Ayer» o «lunes 21 de diciembre»."""
    if d == hoy:
        return di("Hoy")
    if d == hoy - timedelta(days=1):
        return di("Ayer")
    if actual() == "en":
        cola = f" {d.year}" if d.year != hoy.year else ""
        return f"{DIAS_EN[d.weekday()]} {d.day} {nombre_mes(d.month)}{cola}"
    cola = f" de {d.year}" if d.year != hoy.year else ""
    return f"{DIAS[d.weekday()]} {d.day} de {NOMBRES[d.month - 1]}{cola}".capitalize()
