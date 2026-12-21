"""Datos inventados para la web y las pruebas. La app no los usa: no son de nadie."""

from __future__ import annotations

from datetime import date, timedelta

from datos import Datos
from meses import vecino

#: (nombre, icono, tope)
CATEGORIAS = (
    ("Casa", "casa", 68500),
    ("Compra", "compra", 30000),
    ("Facturas", "facturas", 12000),
    ("Transporte", "transporte", 6000),
    ("Comer fuera", "restaurante", 9000),
    ("Ocio", "ocio", 8000),
    ("Gimnasio", "gimnasio", 3500),
    ("Otros", "otros", None),
)
#: (día, categoría, céntimos, nota)
GASTOS = (
    (2, "Compra", 5430, "Compra grande"), (3, "Transporte", 2000, "Bono"), (4, "Comer fuera", 1450, ""),
    (6, "Compra", 2280, ""), (7, "Ocio", 1800, "Cine"), (9, "Transporte", 1500, "Taxi"), (10, "Compra", 4815, ""),
    (12, "Comer fuera", 3260, "Cena con amigos"), (13, "Otros", 1299, "Cargador"), (14, "Compra", 1990, ""),
    (15, "Ocio", 2450, ""), (16, "Transporte", 1650, ""), (17, "Comer fuera", 4890, "Cumpleaños"),
    (18, "Compra", 3725, ""), (19, "Ocio", 1200, ""), (20, "Compra", 860, "Pan y fruta"),
)  # fmt: skip


def llenar(d: Datos, hoy: date) -> None:
    """Un mes y pico de alguien que gana 1.620 € y lo lleva más o menos bien."""
    antes = vecino(d.mes(hoy), -1)
    with d.escribir():
        ids = {n: d.guardar_categoria(n, i, t, antes.ini) for n, i, t in CATEGORIAS}
        d.guardar_fijo("ingreso", "Sueldo", 162000, 1, None, antes.ini)
        d.guardar_fijo("gasto", "Alquiler", 68500, 1, ids["Casa"], antes.ini)
        d.guardar_fijo("gasto", "Gimnasio", 3000, 5, ids["Gimnasio"], antes.ini)
        d.guardar_fijo("gasto", "Internet", 3500, 10, ids["Facturas"], antes.ini)
        d.guardar_fijo("gasto", "Luz", 4200, 28, ids["Facturas"], antes.ini)
        viaje = d.guardar_meta("Vacaciones", "viaje", 60000, 5000)
        movil = d.guardar_meta("Móvil nuevo", "movil", 30000, 2500)
        d.poner_al_dia(hoy)
        for mes in (antes, d.mes(hoy)):
            for dia, cat, cents, nota in GASTOS:
                f = mes.ini + timedelta(days=dia - 1)
                if f <= hoy:
                    n = round(cents * 0.93) if mes == antes else cents
                    d.apuntar("gasto", n, f, categoria_id=ids[cat], nota=nota)
        d.apuntar("ahorro", 5000, antes.ini, meta_id=viaje)
        d.apuntar("ahorro", 15000, antes.ini, meta_id=movil)
        d.apuntar("ahorro", 5000, d.mes(hoy).ini, meta_id=viaje)
        d.ajustar("empezado", "1")
