"""Redacción determinista: convierte un Resultado en texto con cifras y tabla.

Todas las cifras que ve la usuaria salen de aquí (plantillas), nunca del modelo de lenguaje.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config
from .herramientas import LO_QUE_SI_PUEDO, Resultado

ETIQUETAS = {
    "tienda": "Tienda", "mes": "Mes", "semana": "Semana", "dia": "Día", "dia_semana": "Día de la semana",
    "categoria": "Categoría", "subcategoria": "Subcategoría", "producto": "Producto", "canal": "Canal",
    "venta_neta_mxn": "Venta neta (MXN)", "unidades_netas": "Unidades netas", "descuento_mxn": "Descuento (MXN)",
    "devoluciones_mxn": "Devoluciones (MXN)", "unidades_devueltas": "Unidades devueltas",
    "margen_estimado_mxn": "Margen estimado (MXN)", "margen_estimado_pct": "Margen estimado (%)",
    "participacion_pct": "Participación (%)", "variacion_vs_anterior_pct": "Variación vs. anterior (%)",
    "existencia": "Existencia", "punto_reorden": "Punto de reorden", "faltante_para_reorden": "Faltante vs. reorden",
    "bajo_punto_reorden": "¿Bajo reorden?", "venta_diaria_prom_28d": "Venta diaria prom. (28 d)",
    "dias_cobertura_est": "Cobertura estimada (días)", "fecha_caducidad_lote_proximo": "Caducidad lote próximo",
    "dias_para_caducar": "Días para caducar", "fecha_retiro_politica": "Retiro según POL-OPS-014",
    "fecha_ultimo_conteo": "Último conteo", "valor_costo_mxn": "Valor a costo (MXN)",
    "valor_precio_lista_mxn": "Valor a precio de lista (MXN)", "productos": "Productos",
    "productos_bajo_reorden": "Productos bajo reorden", "existencia_unidades": "Existencia (unidades)",
    "ticket_id": "Folio", "fecha_creacion": "Creado", "prioridad": "Prioridad", "estado": "Estado",
    "titulo": "Título", "descripcion": "Descripción", "fecha_cierre": "Cerrado", "horas_resolucion": "Horas de resolución",
    "dias_abierto_al_corte": "Días abierto al corte", "tickets": "Tickets", "pendientes": "Pendientes",
    "horas_resolucion_mediana": "Horas resolución (mediana)", "horas_resolucion_promedio": "Horas resolución (promedio)",
    "tienda_id": "ID", "nombre": "Nombre", "ciudad": "Ciudad", "formato": "Formato", "m2": "m²",
    "fecha_apertura": "Apertura", "canal_ecommerce": "¿Ecommerce?", "sku": "SKU", "perecedero": "Perecedero",
    "vida_util_dias": "Vida útil (días)", "precio_lista_mxn": "Precio lista (MXN)", "costo_mxn": "Costo (MXN)",
    "margen_lista_pct": "Margen de lista (%)", "proveedor_id": "Proveedor", "estatus": "Estatus",
    "fecha_alta": "Alta", "fecha_baja": "Baja", "sku_sustituto": "Sustituto",
}


@dataclass
class Bloque:
    markdown: str
    tabla: pd.DataFrame | None = None
    fuente: str = ""
    avisos: list[str] = field(default_factory=list)
    opciones: list[str] = field(default_factory=list)
    secciones: list = field(default_factory=list)   # [(Seccion, puntaje)] para mostrar el texto original


def dinero(x) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"


def numero(x, decimales: int = 0) -> str:
    if x is None or pd.isna(x):
        return "—"
    if decimales == 0 and float(x).is_integer():
        return f"{int(x):,}"
    return f"{x:,.{decimales or 1}f}"


def pct(x) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x:,.1f} %"


def _fuente(r: Resultado) -> str:
    f = r.fuente
    if not f:
        return ""
    partes = [f"Fuente: {' + '.join(f.get('archivos', []))}"]
    if f.get("filtros"):
        partes.append("filtros: " + "; ".join(f"{k} = {v}" for k, v in f["filtros"].items()))
    if "filas_usadas" in f:
        partes.append(f"filas usadas: {f['filas_usadas']:,}")
    if f.get("calculo"):
        partes.append(f"cálculo: {f['calculo']}")
    return " · ".join(partes)


def _alcance(r: Resultado) -> str:
    f = r.fuente.get("filtros", {})
    tiendas = f.get("tiendas", "")
    todas = tiendas == "T01, T02, T03, T04"
    partes = ["las 4 tiendas" if todas else f"tienda(s) {tiendas}"]
    if f.get("periodo"):
        a, b = f["periodo"].split(" a ")
        partes.append(f"del {a} al {b}")
    for k in ("categoria", "subcategoria", "producto", "canal"):
        if f.get(k):
            partes.append(f"{k} «{f[k]}»")
    return ", ".join(partes)


def _sin_datos(r: Resultado) -> Bloque:
    texto = f"**No tengo ese dato.** {r.mensaje}"
    if r.codigo in ("fuera_de_periodo", "sin_informacion", "producto_no_encontrado"):
        texto += f"\n\n{LO_QUE_SI_PUEDO}"
    if r.estado == "parametro_invalido":
        texto = f"**No pude hacer la consulta.** {r.mensaje}"
    if r.estado == "ambiguo":
        texto = r.mensaje
    return Bloque(texto, opciones=r.opciones)


def _ventas(r: Resultado) -> Bloque:
    t = r.totales
    lineas = [f"**Venta neta: {dinero(t['venta_neta_mxn'])}** — {_alcance(r)}."]
    detalle = (f"Unidades netas: {numero(t['unidades_netas'])} · Descuentos: {dinero(t['descuento_mxn'])} · "
               f"Devoluciones: {dinero(t['devoluciones_mxn'])} ({numero(t['unidades_devueltas'])} unidades)")
    if t.get("margen_estimado_pct") is not None:
        detalle += f" · Margen estimado: {dinero(t['margen_estimado_mxn'])} ({pct(t['margen_estimado_pct'])})"
    lineas.append(detalle)
    tabla = None
    if r.tipo == "agrupado" and r.tabla is not None:
        dims = [c for c in r.parametros.get("agrupar_por") or [] if c in r.tabla.columns]
        tabla = r.tabla
        total_grupos = t.get("grupos_totales", len(tabla))
        if len(dims) == 1:
            dim = dims[0]
            if len(tabla) > 1 and dim not in ("mes", "semana", "dia"):
                orden = tabla.sort_values("venta_neta_mxn", ascending=False)
                mayor, menor = orden.iloc[0], orden.iloc[-1]
                lineas.append(f"Mayor venta neta: **{mayor[dim]}** con {dinero(mayor['venta_neta_mxn'])} "
                              f"({pct(mayor['participacion_pct'])} del total). "
                              + (f"Menor: **{menor[dim]}** con {dinero(menor['venta_neta_mxn'])} "
                                 f"({pct(menor['participacion_pct'])})." if total_grupos == len(tabla) else ""))
            elif dim in ("mes", "semana", "dia"):
                filas = []
                for _, f in tabla.iterrows():
                    var = f.get("variacion_vs_anterior_pct")
                    filas.append(f"- {f[dim]}: {dinero(f['venta_neta_mxn'])}"
                                 + (f" ({'+' if var > 0 else ''}{pct(var)} vs. anterior)" if var is not None and not pd.isna(var) else ""))
                if len(filas) <= 14:
                    lineas.append("\n".join(filas))
        elif len(dims) == 2:
            tabla_pivote = r.tabla.pivot_table(index=dims[0], columns=dims[1], values="venta_neta_mxn",
                                               aggfunc="sum", observed=True)
            tabla_pivote["Total"] = tabla_pivote.sum(axis=1)
            tabla = tabla_pivote.round(2).reset_index()
            tabla.columns = [str(c) for c in tabla.columns]
            lineas.append(f"Venta neta (MXN) por {ETIQUETAS[dims[0]].lower()} y {ETIQUETAS[dims[1]].lower()}:")
        if total_grupos > len(r.tabla):
            lineas.append(f"Se muestran {len(r.tabla)} de {total_grupos} grupos.")
    return Bloque("\n\n".join(lineas), tabla=tabla)


def _inventario(r: Resultado) -> Bloque:
    t = r.totales
    filtro = r.parametros.get("filtro") or "todos"
    desc = {"todos": "en inventario",
            "bajo_punto_reorden": "con existencia igual o menor a su punto de reorden",
            "caduca_pronto": f"cuyo lote más próximo caduca en {r.fuente['filtros'].get('dias_caducidad', 7)} días o menos"}[filtro]
    lineas = [f"**{numero(t['productos'])} registros tienda-producto {desc}** al corte del {config.FECHA_CORTE} "
              f"({_alcance(r)}). Valor a costo: {dinero(t['valor_costo_mxn'])}."]
    if filtro == "caduca_pronto" and r.tabla is not None and len(r.tabla):
        hoy = (r.tabla["fecha_retiro_politica"] <= config.FECHA_CORTE).sum()
        lineas.append(f"De ellos, {numero(hoy)} ya alcanzaron su fecha de retiro según POL-OPS-014 al {config.FECHA_CORTE}.")
    if filtro == "todos" and r.tipo == "lista":
        lineas.append(f"Bajo punto de reorden: {numero(t['productos_bajo_reorden'])}.")
    if r.tipo == "agrupado":
        lineas.append(f"Bajo punto de reorden: {numero(t['productos_bajo_reorden'])}. "
                      f"Valor a precio de lista: {dinero(t['valor_precio_lista_mxn'])}.")
    return Bloque("\n\n".join(lineas), tabla=r.tabla if r.tabla is not None and len(r.tabla) else None)


def _tickets(r: Resultado) -> Bloque:
    t = r.totales
    lineas = [f"**{numero(t['tickets'])} tickets** — {_alcance(r)}. Pendientes (abiertos o en proceso): "
              f"{numero(t['pendientes'])}; resueltos o cerrados: {numero(t['resueltos_o_cerrados'])}."]
    if t.get("horas_resolucion_mediana") is not None:
        lineas.append(f"Tiempo de resolución: mediana {numero(t['horas_resolucion_mediana'], 1)} h, "
                      f"promedio {numero(t['horas_resolucion_promedio'], 1)} h (horas naturales).")
    if r.tipo == "agrupado" and r.tabla is not None and len(r.tabla):
        dim = r.parametros.get("agrupar_por")
        if dim != "mes":
            top = r.tabla.iloc[0]
            lineas.append(f"Con más tickets: **{top[dim]}** ({numero(top['tickets'])}, {pct(top['participacion_pct'])}).")
        if t.get("grupos_totales", 0) > len(r.tabla):
            lineas.append(f"Se muestran {len(r.tabla)} de {t['grupos_totales']} grupos.")
    return Bloque("\n\n".join(lineas), tabla=r.tabla if r.tipo != "total" else None)


def _tiendas(r: Resultado) -> Bloque:
    filas = [f"- **{f.tienda_id} · {f.nombre}** — {f.ciudad}, {f.estado}. Formato {f.formato}, "
             f"{numero(f.m2)} m², abierta el {f.fecha_apertura}. Ecommerce: {f.canal_ecommerce}."
             for f in r.tabla.itertuples()]
    return Bloque("\n".join(filas))


def _catalogo(r: Resultado) -> Bloque:
    return Bloque(f"**{numero(r.totales['productos'])} productos** en el catálogo con esos filtros.",
                  tabla=r.tabla if len(r.tabla) else None)


_FILTROS_INV = {"todos": "todo el inventario", "bajo_punto_reorden": "bajo punto de reorden",
                "caduca_pronto": "próximos a caducar"}
_AGRUP_TICKETS = {"titulo": "tema del ticket"}


def _lista(valores, etiquetas=None) -> str:
    """Nombres internos -> etiquetas legibles en minúscula, sin la unidad ("Venta neta (MXN)" -> "venta neta")."""
    etiquetas = etiquetas or {}
    return ", ".join(etiquetas.get(v, ETIQUETAS.get(v, v)).replace(" (MXN)", "").lower() for v in valores)


def _contar(n: int, palabra: str) -> str:
    return f"{numero(n)} {palabra}" + ("" if n == 1 else "s")


def _cap_tiendas(t) -> str:
    filas = [f"- **{i} · {n}** — {ciudad}, formato {fmt}" + (", con canal Ecommerce." if eco else ", sin Ecommerce.")
             for i, n, ciudad, fmt, eco in t["tiendas"]]
    return "**Tiendas que administras:**\n\n" + "\n".join(filas)


def _cap_politicas(t) -> str:
    partes = ["**Políticas que conozco** (respondo citando documento y sección):"]
    for doc in t["politicas"]:
        linea = f"- **{doc['codigo']} · {doc['titulo']}** — versión {doc['version']}, vigente desde el {doc['vigencia']}."
        if doc["preguntas_faq"]:
            linea += f" {numero(doc['preguntas_faq'])} preguntas frecuentes."
        if doc["secciones"]:
            linea += " Temas: " + "; ".join(doc["secciones"]) + "."
        partes.append(linea)
    partes.append("Si una FAQ difiere de un documento normativo (POL, PRO o MAN), prevalece el normativo, "
                  "como indica la propia FAQ.")
    return "\n\n".join(partes)


def _cap_catalogo(t) -> str:
    filas = [f"- **{c}** ({numero(n)} productos): {', '.join(subs)}" for c, subs, n in t["catalogo"]]
    est = t["estatus"]
    return (f"**Catálogo:** {numero(t['filas']['catalogo'])} productos "
            f"({_contar(est.get('Activo', 0), 'activo')} y {_contar(est.get('Descontinuado', 0), 'descontinuado')}), "
            "con precio de lista, costo, margen de lista, vida útil, proveedor y producto sustituto.\n\n"
            + "\n".join(filas))


def _cap_ventas(t) -> str:
    eco = ", ".join(f"{i} {n}" for i, n, _, _, e in t["tiendas"] if e)
    return (f"**Ventas** del {t['ventas_desde']} al {t['ventas_hasta']} "
            f"({numero(t['filas']['ventas'])} registros diarios por tienda, producto y canal).\n\n"
            f"- **Qué puedo medir:** {_lista(t['metricas_ventas'])}.\n"
            f"- **Cómo puedo agrupar:** {_lista(t['agrupaciones_ventas'])}; también rankings (top N) y "
            "comparaciones entre periodos.\n"
            f"- **Canales:** {', '.join(t['canales'])} (Ecommerce solo en {eco}).\n"
            "- Las devoluciones se registran como ventas negativas y se incluyen en la venta neta.")


def _cap_inventario(t) -> str:
    return (f"**Inventario** al corte del {t['fecha_corte']} "
            f"({numero(t['filas']['inventario'])} registros tienda-producto): existencia, punto de reorden, "
            "caducidad del lote más próximo y fecha del último conteo.\n\n"
            f"- **Filtros:** {_lista(t['filtros_inventario'], _FILTROS_INV)}.\n"
            f"- **Agrupaciones:** {_lista(t['agrupaciones_inventario'])}.\n"
            "- **Cálculos:** valor a costo y a precio de lista, cobertura estimada en días (con la venta de los "
            "últimos 28 días) y fecha de retiro según POL-OPS-014.")


def _cap_tickets(t) -> str:
    return (f"**Tickets de la mesa de servicio** del {t['ventas_desde']} al {t['ventas_hasta']} "
            f"({numero(t['filas']['tickets'])} tickets).\n\n"
            f"- **Categorías:** {', '.join(t['categorias_ticket'])}.\n"
            f"- **Prioridades:** {', '.join(t['prioridades'])}.\n"
            f"- **Estados:** {', '.join(t['estados_ticket'])} (pendientes = Abierto o En proceso).\n"
            f"- **Agrupaciones:** {_lista(t['agrupaciones_tickets'], _AGRUP_TICKETS)}; también la lista de tickets "
            "y los tiempos de resolución (en horas naturales).")


def _cap_preguntas(t) -> str:
    return ("**Algunas preguntas que puedes hacerme:**\n\n" + "\n".join(f"- {e}" for e in t["ejemplos"])
            + "\n\nTambién puedes combinar filtros (tienda, periodo, categoría, producto o canal) y preguntar "
              "por reglas de las políticas.")


_NO_TENGO = ("**No tengo:** merma real registrada por tienda, número de clientes o tráfico, ventas por hora, "
             "datos personales, metas, pronósticos, información posterior a la cobertura ni datos de otras empresas.")


def _cap_general(t) -> str:
    f = t["filas"]
    tiendas = ", ".join(f"{i} {n}" for i, n, *_ in t["tiendas"])
    politicas = "\n".join(f"  - **{d['codigo']}** · {d['titulo']}" for d in t["politicas"])
    return (
        "**Esto es lo que puedo consultar:**\n\n"
        f"- **Tiendas:** {tiendas}.\n"
        f"- **Ventas** del {t['ventas_desde']} al {t['ventas_hasta']} ({numero(f['ventas'])} registros): "
        "venta neta, unidades, descuentos y devoluciones por tienda, periodo, categoría, producto o canal; "
        "rankings y comparaciones.\n"
        f"- **Inventario** al {t['fecha_corte']} ({numero(f['inventario'])} registros tienda-producto): "
        "productos bajo punto de reorden, próximos a caducar (con su fecha de retiro según la política), "
        "cobertura estimada y valor a costo.\n"
        f"- **Catálogo** ({numero(f['catalogo'])} productos): precios, costos, márgenes de lista y estatus.\n"
        f"- **Tickets de la mesa de servicio** del mismo periodo ({numero(f['tickets'])} tickets): "
        "conteos por estado, prioridad, categoría o tienda, y tiempos de resolución.\n"
        f"- **Políticas internas**, citando documento y sección:\n{politicas}\n\n"
        "Puedes pedirme el detalle de cada tema (por ejemplo «¿qué políticas tienes?» o «¿qué hay en el "
        "catálogo?») o ejemplos de preguntas."
    )


_CAPACIDADES = {"general": _cap_general, "tiendas": _cap_tiendas, "politicas": _cap_politicas,
                "catalogo": _cap_catalogo, "ventas": _cap_ventas, "inventario": _cap_inventario,
                "tickets": _cap_tickets, "preguntas": _cap_preguntas}


def _capacidades(r: Resultado) -> Bloque:
    tema = r.totales.get("tema", "general")
    texto = _CAPACIDADES[tema](r.totales)
    if tema in ("general", "preguntas"):
        texto += "\n\n" + _NO_TENGO
    return Bloque(texto)


def redactar(r: Resultado) -> Bloque:
    if r.estado != "ok":
        b = _sin_datos(r)
    elif r.herramienta == "consultar_ventas":
        b = _ventas(r)
    elif r.herramienta == "consultar_inventario":
        b = _inventario(r)
    elif r.herramienta == "consultar_tickets":
        b = _tickets(r)
    elif r.herramienta == "info_tiendas":
        b = _tiendas(r)
    elif r.herramienta == "consultar_catalogo":
        b = _catalogo(r)
    elif r.herramienta == "buscar_politicas":
        b = Bloque("", secciones=r.secciones)
    elif r.herramienta == "describir_capacidades":
        b = _capacidades(r)
    else:
        b = Bloque(r.mensaje)
    b.avisos = [texto for _, texto in r.advertencias]
    b.fuente = _fuente(r) if r.estado == "ok" else ""
    return b
