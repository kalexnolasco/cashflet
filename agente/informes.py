"""Lo que el agente lee: las cuentas en JSON, un informe para leer y los avisos."""

from __future__ import annotations

from datetime import date, timedelta

from almacen import Vista

import cuentas
from datos import Movimiento
from dinero import euros
from meses import NOMBRES, Mes, corta, dia_en, vecino


def dinero(cents: int) -> str:
    return euros(cents, corto=True).replace(" ", " ")


def mes_pedido(v: Vista, texto: str | None, hoy: date) -> Mes:
    """`AAAA-MM`, «actual» o «anterior». Con el mes empezado otro día, es el que se llama así en la app."""
    actual = v.datos.mes(hoy)
    if not texto or texto == "actual":
        return actual
    if texto == "anterior":
        return vecino(actual, -1)
    try:
        anio, mes = (int(x) for x in texto.split("-"))
        cerca = v.datos.mes(dia_en(anio, mes, 15))
    except ValueError as exc:
        raise ValueError("El mes va así: 2026-12, «actual» o «anterior».") from exc
    candidatos = (cerca, vecino(cerca, 1), vecino(cerca, -1))
    return next((m for m in candidatos if (m.anio, m.nombre) == (anio, NOMBRES[mes - 1])), cerca)


def apunte(v: Vista, m: Movimiento, cats: dict, metas: dict) -> dict:
    tipo = m.tipo
    if m.cents < 0:
        tipo = "devolucion" if m.tipo == "gasto" else "sacar"
    d = {
        "id": v.ref(m.id), "tipo": tipo, "fecha": m.fecha.isoformat(), "euros": dinero(abs(m.cents)),
        "cents": abs(m.cents), "nota": m.nota,
    }  # fmt: skip
    if m.categoria_id is not None:
        d["categoria"] = cats.get(m.categoria_id, "")
    if m.meta_id is not None:
        d["meta"] = metas.get(m.meta_id, "")
    d["fijo"] = m.fijo_id is not None
    d["del_agente"] = m.id in v.nuevas.values() or m.id in v.marcas.values()
    d["en_el_movil"] = m.id not in v.nuevas.values()
    return d


def apuntes(v: Vista, movs: list[Movimiento]) -> list[dict]:
    cats = {c.id: c.nombre for c in v.datos.categorias(archivadas=True)}
    metas = {m.id: m.nombre for m in v.datos.metas()}
    return [apunte(v, m, cats, metas) for m in movs]


def resumen(v: Vista, mes: Mes, hoy: date) -> dict:
    r = cuentas.resumir(v.datos, mes, hoy)
    dif = cuentas.comparar(v.datos, r)
    return {
        "mes": f"{mes.nombre} {mes.anio}",
        "desde": mes.ini.isoformat(),
        "hasta": mes.fin.isoformat(),
        "frase": cuentas.frase(r).replace(" ", " "),
        "queda": dinero(r.queda),
        "al_dia": None if r.cerrado else dinero(r.al_dia),
        "dias_que_quedan": r.dias,
        "entra": dinero(r.entra),
        "gastado": dinero(r.gastos),
        "ahorrado": dinero(r.ahorro),
        "fijos_por_pagar": dinero(r.por_pagar),
        "ahorro_por_apartar": dinero(r.por_ahorrar),
        "gasto_frente_al_mes_anterior": None if dif is None else ("+" if dif > 0 else "") + dinero(dif),
        "categorias": [
            {
                "nombre": x.categoria.nombre,
                "gastado": dinero(x.gastado),
                "tope": None if x.tope is None else dinero(x.tope),
                "queda": None if x.queda is None else dinero(x.queda),
                "estado": x.estado,
            }
            for x in r.lineas
        ],
        "fijos_que_faltan": [
            {"nombre": f.nombre, "tipo": f.tipo, "fecha": d.isoformat(), "euros": dinero(f.cents)}
            for d, f in r.pendientes
        ],
        "metas": [
            {
                "nombre": m.nombre,
                "guardado": dinero(m.guardado),
                "objetivo": dinero(m.objetivo),
                "falta": dinero(m.falta),
            }
            for m in v.datos.metas()
        ],
    }


def informe(v: Vista, mes: Mes, hoy: date) -> str:
    """El mes en texto, listo para leer o reenviar."""
    r = resumen(v, mes, hoy)
    lin = [f"{r['mes'].capitalize()}", r["frase"], "", f"Entra: {r['entra']}", f"Gastado: {r['gastado']}"]
    if r["gasto_frente_al_mes_anterior"]:
        lin[-1] += f" ({r['gasto_frente_al_mes_anterior']} frente al mes anterior)"
    lin += [f"Ahorrado: {r['ahorrado']}", f"Queda: {r['queda']}"]
    con = [c for c in r["categorias"] if c["gastado"] != "0 €" or c["tope"]]
    if con:
        marca = {cuentas.BIEN: "", cuentas.CERCA: " · cerca del tope", cuentas.PASADO: " · pasada"}
        lin += ["", "Por categoría"]
        lin += [
            f"- {c['nombre']}: {c['gastado']}" + (f" de {c['tope']}" if c["tope"] else "") + marca[c["estado"]]
            for c in con
        ]
    if r["fijos_que_faltan"]:
        lin += ["", "Falta por llegar"]
        lin += [
            f"- {corta(date.fromisoformat(f['fecha']))}: {f['nombre']}, {f['euros']}" for f in r["fijos_que_faltan"]
        ]
    if r["metas"]:
        lin += ["", "Metas"] + [f"- {m['nombre']}: {m['guardado']} de {m['objetivo']}" for m in r["metas"]]
    return "\n".join(lin)


def avisos(v: Vista, hoy: date) -> list[tuple[str, str]]:
    """[(clave, texto)] de lo que toca decir hoy. La clave evita repetirlo."""
    d, mes, out = v.datos, v.datos.mes(hoy), []
    for x in cuentas.resumir(d, mes, hoy).lineas:
        if x.estado == cuentas.BIEN:
            continue
        clave = f"tope:{mes.clave}:{x.categoria.id}:{x.estado}"
        if x.estado == cuentas.PASADO:
            out.append((clave, f"{x.categoria.nombre}: te has pasado {dinero(-x.queda)} del tope de {dinero(x.tope)}."))
        else:
            out.append(
                (
                    clave,
                    f"{x.categoria.nombre}: llevas {dinero(x.gastado)} de {dinero(x.tope)}. Quedan {dinero(x.queda)}.",
                )
            )
    manana = hoy + timedelta(days=1)
    for f, fijo in d.pendientes(d.mes(manana)):
        if f == manana and fijo.tipo == "gasto":
            out.append((f"fijo:{fijo.id}:{f}", f"Mañana llega {fijo.nombre}: {dinero(fijo.cents)}."))
    if hoy == mes.ini and d.movimientos(vecino(mes, -1)):
        out.append((f"cierre:{mes.clave}", "Cierre de mes. " + informe(v, vecino(mes, -1), hoy)))
    elif hoy.weekday() == 0:
        desde = hoy - timedelta(days=7)
        g = sum(m.cents for m in d.movimientos() if m.tipo == "gasto" and desde <= m.fecha < hoy)
        frase = cuentas.frase(cuentas.resumir(d, mes, hoy)).replace(" ", " ")
        out.append((f"semana:{hoy}", f"La semana pasada gastaste {dinero(g)}. {frase}"))
    return out
