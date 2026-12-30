"""Las cuentas del mes: lo que queda de verdad, por día y por categoría."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from datos import Categoria, Datos, Fijo, Meta
from idioma import di
from meses import Mes, vecino

BIEN, CERCA, PASADO = "bien", "cerca", "pasado"
#: Desde qué parte del tope se avisa.
AVISO = 0.8


@dataclass(frozen=True)
class Linea:
    """Una categoría en un mes."""

    categoria: Categoria
    gastado: int
    tope: int | None
    fijo: int = 0  # la parte que viene de gastos fijos

    @property
    def queda(self) -> int | None:
        return None if self.tope is None else self.tope - self.gastado

    @property
    def parte(self) -> float:
        """Cuánto de la barra se llena, de 0 a 1."""
        if not self.tope:
            return 1.0 if self.gastado else 0.0
        return max(0.0, min(1.0, self.gastado / self.tope))

    @property
    def estado(self) -> str:
        if self.tope is None:
            return BIEN
        if self.gastado > self.tope:
            return PASADO
        # El alquiler siempre está al 100 %: eso no es un aviso, es el plan.
        if self.gastado > self.fijo and self.gastado >= self.tope * AVISO:
            return CERCA
        return BIEN


@dataclass(frozen=True)
class Resumen:
    mes: Mes
    hoy: date
    ingresos: int  # los apuntados
    gastos: int
    ahorro: int
    por_cobrar: int
    por_pagar: int
    por_ahorrar: int
    lineas: list[Linea] = field(default_factory=list)
    pendientes: list[tuple[date, Fijo]] = field(default_factory=list)

    @property
    def entra(self) -> int:
        return self.ingresos + self.por_cobrar

    @property
    def queda(self) -> int:
        """Lo que puedes gastar: ya descontados los fijos que faltan y lo que quieres ahorrar."""
        return self.entra - self.gastos - self.ahorro - self.por_pagar - self.por_ahorrar

    @property
    def dias(self) -> int:
        return self.mes.dias_que_quedan(self.hoy)

    @property
    def al_dia(self) -> int:
        """Euros enteros por día hasta fin de mes, hacia abajo. En céntimos."""
        return max(0, self.queda) // max(1, self.dias) // 100 * 100

    @property
    def lleno(self) -> float:
        """Cuánto le queda al bote, de 0 a 1."""
        return max(0.0, min(1.0, self.queda / self.entra)) if self.entra > 0 else 0.0

    @property
    def cerrado(self) -> bool:
        return self.hoy > self.mes.fin

    @property
    def estado(self) -> str:
        if self.entra <= 0:  # sin ingresos no hay con qué comparar
            return BIEN
        if self.queda < 0:
            return PASADO
        # A mitad de mes con medio bote vas bien: se compara con los días que faltan.
        total = (self.mes.fin - self.mes.ini).days + 1
        if self.entra and not self.cerrado and self.lleno < 0.1 and self.dias / total > 0.2:
            return CERCA
        return BIEN


def ahorro_pendiente(metas: list[Meta], aportado: dict[int, int]) -> int:
    """Lo que falta por guardar este mes, sin pasarse de lo que le falta a cada meta."""
    total = 0
    for m in metas:
        falta_del_mes = max(0, m.mensual - max(0, aportado.get(m.id, 0)))
        total += min(falta_del_mes, m.falta)
    return total


def aportado_en(datos: Datos, mes: Mes) -> dict[int, int]:
    """Lo guardado este mes en cada meta. Lo que se saca no cuenta: si no, volvería a apartarse solo."""
    out: dict[int, int] = {}
    for m in datos.movimientos(mes):
        if m.tipo == "ahorro" and m.meta_id is not None and m.cents > 0:
            out[m.meta_id] = out.get(m.meta_id, 0) + m.cents
    return out


def resumir(datos: Datos, mes: Mes, hoy: date) -> Resumen:
    movs = datos.movimientos(mes)
    suma = {t: sum(m.cents for m in movs if m.tipo == t) for t in ("ingreso", "gasto", "ahorro")}
    vivo = hoy <= mes.fin
    pendientes = datos.pendientes(mes) if vivo else []
    actual = mes.contiene(hoy)

    gastado: dict[int, int] = {}
    fijo: dict[int, int] = {}
    for m in movs:
        if m.tipo == "gasto" and m.categoria_id is not None:
            gastado[m.categoria_id] = gastado.get(m.categoria_id, 0) + m.cents
            if m.fijo_id is not None:
                fijo[m.categoria_id] = fijo.get(m.categoria_id, 0) + m.cents
    topes = datos.topes(mes)
    lineas = [
        Linea(c, gastado.get(c.id, 0), topes.get(c.id), fijo.get(c.id, 0))
        for c in datos.categorias(archivadas=True)
        if not c.archivada or gastado.get(c.id)
    ]
    return Resumen(
        mes=mes,
        hoy=hoy,
        ingresos=suma["ingreso"],
        gastos=suma["gasto"],
        ahorro=suma["ahorro"],
        por_cobrar=sum(f.cents for _, f in pendientes if f.tipo == "ingreso"),
        por_pagar=sum(f.cents for _, f in pendientes if f.tipo == "gasto"),
        por_ahorrar=ahorro_pendiente(datos.metas(), aportado_en(datos, mes)) if actual else 0,
        lineas=lineas,
        pendientes=pendientes,
    )


def comparar(datos: Datos, r: Resumen) -> int | None:
    """Cuánto más (o menos) se gastó que el mes anterior. None si de aquel no hay nada."""
    antes = datos.movimientos(vecino(r.mes, -1))
    gastos = sum(m.cents for m in antes if m.tipo == "gasto")
    return r.gastos - gastos if gastos else None


def frase(r: Resumen) -> str:
    """Una frase que dice cómo vas."""
    from dinero import euros
    from meses import corta

    if r.entra <= 0 and r.cerrado:
        return di("Ese mes no apuntaste ningún ingreso.")
    if r.entra <= 0:
        return di("Apunta cuánto entra al mes y te digo cuánto puedes gastar.")
    if r.cerrado:
        if r.queda < 0:
            return di("Cerraste el mes {x} por encima.", x=euros(-r.queda, corto=True))
        return di("Mes cerrado.") if r.queda == 0 else di("Te sobraron {x}.", x=euros(r.queda, corto=True))
    if r.queda < 0:
        return di("Te has pasado {x}. Toca frenar hasta el {dia}.", x=euros(-r.queda, corto=True), dia=corta(r.mes.fin))
    if r.al_dia == 0:
        return di("Queda menos de 1 € al día hasta el {dia}.", dia=corta(r.mes.fin))
    if r.dias == 1:
        return di("Es el último día del mes.")
    return di("Puedes gastar {x} al día hasta el {dia}.", x=euros(r.al_dia, corto=True), dia=corta(r.mes.fin))
