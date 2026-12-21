"""Los iconos de categorías y metas: una clave que se guarda, su dibujo y un color de apoyo."""

from __future__ import annotations

import flet as ft

_VERDE, _AMARILLO, _CORAL, _AZUL, _LILA = "#DDEFE3", "#FBEBB5", "#F8DCD2", "#DCE8F0", "#EADFF2"

ICONOS: dict[str, tuple[str, str, str]] = {
    "casa": (ft.Icons.HOME_ROUNDED, _VERDE, "Casa"),
    "compra": (ft.Icons.SHOPPING_CART_ROUNDED, _AMARILLO, "Compra"),
    "facturas": (ft.Icons.LIGHTBULB_ROUNDED, _AZUL, "Facturas"),
    "transporte": (ft.Icons.DIRECTIONS_BUS_ROUNDED, _LILA, "Transporte"),
    "coche": (ft.Icons.DIRECTIONS_CAR_ROUNDED, _LILA, "Coche"),
    "restaurante": (ft.Icons.LOCAL_PIZZA_ROUNDED, _CORAL, "Comer fuera"),
    "cafe": (ft.Icons.LOCAL_CAFE_ROUNDED, _CORAL, "Café"),
    "ocio": (ft.Icons.CELEBRATION_ROUNDED, _AMARILLO, "Ocio"),
    "gimnasio": (ft.Icons.FITNESS_CENTER_ROUNDED, _VERDE, "Gimnasio"),
    "salud": (ft.Icons.MEDICAL_SERVICES_ROUNDED, _CORAL, "Salud"),
    "ropa": (ft.Icons.CHECKROOM_ROUNDED, _LILA, "Ropa"),
    "belleza": (ft.Icons.CONTENT_CUT_ROUNDED, _LILA, "Peluquería"),
    "ninos": (ft.Icons.CHILD_CARE_ROUNDED, _AMARILLO, "Niños"),
    "estudios": (ft.Icons.SCHOOL_ROUNDED, _AZUL, "Estudios"),
    "mascota": (ft.Icons.PETS_ROUNDED, _CORAL, "Mascota"),
    "suscripciones": (ft.Icons.PLAY_CIRCLE_ROUNDED, _AZUL, "Suscripciones"),
    "movil": (ft.Icons.PHONE_ANDROID_ROUNDED, _AZUL, "Móvil"),
    "regalos": (ft.Icons.CARD_GIFTCARD_ROUNDED, _CORAL, "Regalos"),
    "viaje": (ft.Icons.BEACH_ACCESS_ROUNDED, _AMARILLO, "Viaje"),
    "ahorro": (ft.Icons.SAVINGS_ROUNDED, _VERDE, "Ahorro"),
    "deudas": (ft.Icons.ACCOUNT_BALANCE_ROUNDED, _AZUL, "Banco"),
    "otros": (ft.Icons.CATEGORY_ROUNDED, _VERDE, "Otros"),
}
OTRO = ICONOS["otros"]

#: Las que se ofrecen al empezar. (nombre, icono, marcada)
SUGERIDAS = (
    ("Casa", "casa", True),
    ("Compra", "compra", True),
    ("Facturas", "facturas", True),
    ("Transporte", "transporte", True),
    ("Comer fuera", "restaurante", True),
    ("Ocio", "ocio", True),
    ("Gimnasio", "gimnasio", False),
    ("Salud", "salud", False),
    ("Ropa", "ropa", False),
    ("Niños", "ninos", False),
    ("Suscripciones", "suscripciones", False),
    ("Otros", "otros", True),
)
