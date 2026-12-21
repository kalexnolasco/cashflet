"""Los toques, de uno en uno y solo si lo tocado sigue en pantalla.

Flet reparte cada toque a un hilo distinto: dos toques rápidos a una categoría apuntaban el gasto dos veces y, tecleando
deprisa, se podía perder una cifra. Aquí van en fila, y el que llega a un botón que ya se retiró no hace nada.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import flet as ft


def vale(e) -> bool:
    """¿Sigue en pantalla el botón que se tocó?

    Solo se miran los botones: los avisos del móvil (girar, volver de otra app, Atrás) vienen de la página, que no tiene
    página, y tienen que llegar siempre.
    """
    c = getattr(e, "control", None)
    return not isinstance(c, ft.Container) or c.page is not None


def en_fila(page: ft.Page) -> None:
    page._Page__executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="toques")
    original = page.run_thread

    def run_thread(handler, *args, **kwargs):
        def atender(*a, **k):
            if not a or vale(a[0]):
                handler(*a, **k)

        original(atender, *args, **kwargs)

    page.run_thread = run_thread
