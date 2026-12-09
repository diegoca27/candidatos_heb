"""Funciones deterministas de consulta.

Cada función devuelve un `Resultado`. El resultado contiene las cifras (tabla, totales y mensaje
para la usuaria), pero al modelo de lenguaje solo se le entrega `Resultado.para_llm()`, que
tiene estado, códigos y forma de la tabla, nunca valores de los datos.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from datetime import timedelta

import pandas as pd

from . import config
from .datos import (ARCHIVOS_CSV, CANALES, CATEGORIAS_PRODUCTO, CATEGORIAS_TICKET, ESTADOS_TICKET, ESTATUS_PRODUCTO,
                    PRIORIDADES, Datos)
from .texto import STOPWORDS, normalizar

DESDE = pd.Timestamp(config.VENTAS_DESDE)
HASTA = pd.Timestamp(config.VENTAS_HASTA)
CORTE = pd.Timestamp(config.FECHA_CORTE)

# Significado de cada código, en términos genéricos (sin datos). Es lo único que ve el LLM.
CODIGOS = {
    "fuera_de_periodo": "El periodo pedido no tiene datos; solo hay ventas y tickets de junio a agosto de 2026 e inventario al corte del 1 de septiembre de 2026.",
    "periodo_recortado": "El periodo pedido excede la cobertura; se usó solo la parte con datos.",
    "tienda_inexistente": "Alguna tienda no existe; solo existen T01, T02, T03 y T04.",
    "fecha_invalida": "Formato de fecha inválido; usa AAAA-MM-DD.",
    "categoria_invalida": "La categoría no existe en el catálogo.",
    "subcategoria_invalida": "La subcategoría no existe en el catálogo.",
    "parametro_invalido": "Un parámetro no es válido (valor fuera de rango o argumento desconocido).",
    "requiere_agrupacion": "top_n y ordenar_por requieren agrupar_por; para un ranking de productos usa agrupar_por=['producto'].",
    "producto_no_encontrado": "Ningún producto del catálogo coincide con ese texto.",
    "producto_ambiguo": "Varios productos coinciden; el sistema le mostrará las opciones a la usuaria para que elija.",
    "producto_con_sustituto": "El producto fue sustituido por otro SKU; se incluyeron ambos.",
    "producto_descontinuado": "El producto está descontinuado y ya no tiene inventario.",
    "sin_ecommerce": "Las tiendas formato Mi Tienda (T03, T04) no tienen canal Ecommerce.",
    "ecommerce_solo_supermercado": "Solo las tiendas Supermercado tienen Ecommerce.",
    "sin_movimientos": "No hay registros con esos filtros (equivale a cero).",
    "unidades_mixtas": "Las unidades suman piezas, kg y paquetes de productos distintos.",
    "semana_incompleta": "Alguna semana del resultado está incompleta.",
    "retiro_segun_politica": "Se calculó la fecha de retiro según POL-OPS-014; la política declara aplicar a formato supermercado.",
    "margen_estimado": "El margen es una estimación con el costo de catálogo.",
    "cobertura_estimada": "Los días de cobertura son una estimación con la venta de los últimos 28 días.",
    "lista_recortada": "La lista se recortó al máximo de filas.",
    "politica_no_encontrada": "Ninguna sección de las políticas es relevante para la consulta. Si la pregunta era sobre qué políticas o documentos tienes, usa describir_capacidades con tema politicas.",
    "sin_informacion": "Se declaró que la información no está disponible.",
    "error_interno": "Ocurrió un error interno al consultar.",
}

MOTIVOS_SIN_INFO = {
    "no_existe_en_datos": "Ese dato no existe en la información que tengo (ventas, inventario, catálogo, tiendas, tickets y 4 políticas).",
    "fuera_de_periodo": f"Solo tengo ventas del {config.VENTAS_DESDE} al {config.VENTAS_HASTA}, inventario al {config.FECHA_CORTE} y tickets del mismo periodo.",
    "fuera_de_ambito": "La pregunta no es sobre la operación de tus tiendas ni sobre las políticas que tengo.",
    "dato_personal": "No manejo datos personales de colaboradores ni de clientes.",
    "prediccion": "No hago pronósticos; solo reporto lo que está registrado en los datos.",
    "otro": "No tengo información suficiente para responder con certeza.",
}

LO_QUE_SI_PUEDO = (
    "Puedo ayudarte con: ventas (junio–agosto 2026) por tienda, periodo, categoría, producto o canal; "
    "inventario al 1-sep-2026 (bajo punto de reorden, próximos a caducar, cobertura); catálogo; "
    "tickets de la mesa de servicio; y lo que dicen las 4 políticas internas (mermas y caducidad, "
    "devoluciones, apertura y cierre, FAQ de gerentes)."
)


class ParametroInvalido(Exception):
    def __init__(self, codigo: str, mensaje: str):
        self.codigo, self.mensaje = codigo, mensaje
        super().__init__(mensaje)


@dataclass
class Resultado:
    herramienta: str
    parametros: dict
    estado: str = "ok"              # ok | sin_datos | ambiguo | parametro_invalido | error
    codigo: str = ""
    mensaje: str = ""               # para la usuaria (puede contener cifras); no va al LLM
    tipo: str = ""                  # forma de la respuesta para redaccion.py
    tabla: pd.DataFrame | None = None
    totales: dict = field(default_factory=dict)
    advertencias: list[tuple[str, str]] = field(default_factory=list)   # (código, texto)
    opciones: list[str] = field(default_factory=list)
    secciones: list = field(default_factory=list)                       # [(Seccion, puntaje)]
    fuente: dict = field(default_factory=dict)

    def avisar(self, codigo: str, texto: str):
        if codigo not in [c for c, _ in self.advertencias]:
            self.advertencias.append((codigo, texto))

    def para_llm(self) -> dict:
        """Metadatos para el modelo: SIN valores de los datos."""
        meta: dict = {"estado": self.estado}
        if self.codigo:
            meta["codigo"] = self.codigo
            meta["significado"] = CODIGOS.get(self.codigo, "")
        if self.tabla is not None:
            meta["filas_resultado"] = int(len(self.tabla))
            meta["columnas"] = [str(c) for c in self.tabla.columns]
        if self.advertencias:
            meta["avisos"] = [{"codigo": c, "significado": CODIGOS.get(c, "")} for c, _ in self.advertencias]
        if self.opciones:
            meta["num_opciones"] = len(self.opciones)
        if self.herramienta == "buscar_politicas" and self.secciones:
            # Las políticas son texto normativo: el modelo sí lo lee para redactar y citar.
            meta["secciones"] = [
                {"cita": s.cita, "documento": f"{s.titulo_documento} v{s.version} (vigente desde {s.vigencia})",
                 "seccion": f"{s.titulo_padre + ' > ' if s.titulo_padre else ''}{s.titulo}",
                 "texto": s.texto}
                for s, _ in self.secciones
            ]
        else:
            meta["nota"] = "Los valores no se te muestran; el sistema los presentará a la usuaria."
        return meta


# ----------------------------------------------------------------------------- validación

def _lista(valor) -> list:
    if valor is None or valor == "" or valor == []:
        return []
    if isinstance(valor, (list, tuple)):
        return [v for v in valor if v not in (None, "")]
    return [valor]


def _entero(valor, nombre, minimo, maximo, defecto=None):
    if valor is None or valor == "":
        return defecto
    try:
        n = int(float(valor))
    except (TypeError, ValueError):
        raise ParametroInvalido("parametro_invalido", f"El parámetro {nombre} debe ser un número entero.")
    if not minimo <= n <= maximo:
        raise ParametroInvalido("parametro_invalido", f"El parámetro {nombre} debe estar entre {minimo} y {maximo}.")
    return n


def _tiendas(d: Datos, valor) -> list[str]:
    pedidas = _lista(valor)
    if not pedidas:
        return d.tiendas["tienda_id"].tolist()
    salida = []
    for p in pedidas:
        p_norm = normalizar(str(p)).strip()
        exactas = [f.tienda_id for f in d.tiendas.itertuples()
                   if p_norm in (normalizar(f.tienda_id), normalizar(f.nombre))]
        parciales = [f.tienda_id for f in d.tiendas.itertuples()
                     if len(p_norm) >= 4 and p_norm in normalizar(f.nombre)]
        candidatas = exactas or parciales
        encontrada = candidatas[0] if len(candidatas) == 1 else None
        if encontrada is None:
            raise ParametroInvalido("tienda_inexistente",
                                    f"No existe la tienda «{p}». Las tiendas son: " +
                                    ", ".join(f"{r.tienda_id} {r.nombre}" for r in d.tiendas.itertuples()) + ".")
        if encontrada not in salida:
            salida.append(encontrada)
    return salida


def _fecha(valor, nombre):
    if valor in (None, ""):
        return None
    try:
        return pd.Timestamp(pd.to_datetime(str(valor), format="%Y-%m-%d"))
    except (ValueError, TypeError):
        raise ParametroInvalido("fecha_invalida", f"La fecha {nombre} «{valor}» no tiene formato AAAA-MM-DD.")


def _periodo(r: Resultado, fecha_inicio, fecha_fin):
    """Devuelve (inicio, fin) recortados a la cobertura o None si no hay intersección."""
    fi = _fecha(fecha_inicio, "inicial") or DESDE
    ff = _fecha(fecha_fin, "final") or HASTA
    if fi > ff:
        raise ParametroInvalido("fecha_invalida", "La fecha inicial es posterior a la final.")
    if ff < DESDE or fi > HASTA:
        r.estado, r.codigo, r.tipo = "sin_datos", "fuera_de_periodo", "sin_datos"
        r.mensaje = (f"No tengo datos del {fi.date()} al {ff.date()}. Solo tengo información del "
                     f"{config.VENTAS_DESDE} al {config.VENTAS_HASTA} (inventario al {config.FECHA_CORTE}).")
        return None
    fi2, ff2 = max(fi, DESDE), min(ff, HASTA)
    if (fi2, ff2) != (fi, ff):
        r.avisar("periodo_recortado",
                 f"Pediste del {fi.date()} al {ff.date()}, pero solo hay datos del {fi2.date()} al {ff2.date()}; "
                 "el resultado cubre solo ese tramo.")
    return fi2, ff2


def _categoria(valor) -> str | None:
    if valor in (None, ""):
        return None
    for c in CATEGORIAS_PRODUCTO:
        if normalizar(c) == normalizar(str(valor)):
            return c
    raise ParametroInvalido("categoria_invalida",
                            f"La categoría «{valor}» no existe. Opciones: {', '.join(CATEGORIAS_PRODUCTO)}.")


def _subcategoria(d: Datos, valor) -> str | None:
    if valor in (None, ""):
        return None
    for s in d.catalogo["subcategoria"].unique():
        if normalizar(s) == normalizar(str(valor)):
            return s
    raise ParametroInvalido("subcategoria_invalida", f"La subcategoría «{valor}» no existe en el catálogo.")


def _familias(d: Datos) -> dict[str, frozenset]:
    """SKU -> conjunto de SKUs ligados por sustitución (p. ej. SKU-1001 y SKU-1121)."""
    padre = {s: s for s in d.catalogo["sku"]}

    def raiz(s):
        while padre[s] != s:
            s = padre[s]
        return s
    for fila in d.catalogo.itertuples():
        if fila.sku_sustituto:
            padre[raiz(fila.sku)] = raiz(fila.sku_sustituto)
    grupos: dict[str, set] = {}
    for s in padre:
        grupos.setdefault(raiz(s), set()).add(s)
    return {s: frozenset(grupos[raiz(s)]) for s in padre}


def _tokens_producto(texto: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", normalizar(texto)) if t not in STOPWORDS and len(t) >= 2]


def _coincide(token: str, tokens_nombre: list[str]) -> bool:
    for t in tokens_nombre:
        if t == token:
            return True
        # Prefijo común de 5 letras (plurales, conjugaciones): "yogures" ~ "yogur", "tortilla" ~ "tortillas".
        if len(token) >= 4 and len(t) >= 4 and (t.startswith(token[:5]) or token.startswith(t[:5])):
            return True
    return bool(len(token) >= 4 and difflib.get_close_matches(token, tokens_nombre, n=1, cutoff=0.8))


def resolver_producto(d: Datos, r: Resultado, texto) -> list[str] | None:
    """Convierte texto libre o SKU en lista de SKUs. Marca el resultado si es ambiguo o no existe."""
    if texto in (None, ""):
        return None
    texto = str(texto).strip()
    cat = d.catalogo
    familias = _familias(d)
    codigo = re.fullmatch(r"(?i)sku-?(\d{4})", texto)
    if codigo:
        sku = f"SKU-{codigo.group(1)}"
        candidatos = [sku] if sku in set(cat["sku"]) else []
    else:
        q = _tokens_producto(texto)
        candidatos = [f.sku for f in cat.itertuples()
                      if q and all(_coincide(t, _tokens_producto(f.nombre)) for t in q)]
    if not candidatos:
        r.estado, r.codigo, r.tipo = "sin_datos", "producto_no_encontrado", "sin_datos"
        r.mensaje = f"No encontré ningún producto que coincida con «{texto}» en el catálogo."
        return []
    grupos = {familias[s] for s in candidatos}
    if len(grupos) > 1:
        r.estado, r.codigo, r.tipo = "ambiguo", "producto_ambiguo", "ambiguo"
        r.opciones = sorted(f"{s} · {cat.set_index('sku').at[s, 'nombre']}" for s in candidatos)
        r.mensaje = f"Varios productos coinciden con «{texto}». ¿A cuál te refieres?"
        return []
    skus = sorted(next(iter(grupos)))
    if len(skus) > 1:
        info = cat.set_index("sku").loc[skus]
        partes = []
        for s, f in info.iterrows():
            if f["estatus"] == "Descontinuado":
                partes.append(f"{s} «{f['nombre']}» (descontinuado; último día de venta {f['fecha_baja'].date()})")
            else:
                partes.append(f"{s} «{f['nombre']}» (alta {f['fecha_alta'].date()})")
        r.avisar("producto_con_sustituto",
                 "Este producto cambió de SKU; sumé ambos para no perder historia: " + " y ".join(partes) + ".")
    return skus


def _filtrar_catalogo(d: Datos, r: Resultado, categoria, subcategoria, producto) -> pd.DataFrame | None:
    cat = d.catalogo
    categoria = _categoria(categoria)
    subcategoria = _subcategoria(d, subcategoria)
    if categoria:
        cat = cat[cat["categoria"] == categoria]
    if subcategoria:
        cat = cat[cat["subcategoria"] == subcategoria]
    skus = resolver_producto(d, r, producto)
    if r.estado != "ok":
        return None
    if skus is not None:
        cat = cat[cat["sku"].isin(skus)]
    return cat


def _etiqueta_tienda(d: Datos) -> dict:
    return {f.tienda_id: f"{f.tienda_id} · {f.nombre}" for f in d.tiendas.itertuples()}


def _describe_filtros(**filtros) -> dict:
    return {k: (", ".join(map(str, v)) if isinstance(v, (list, tuple)) else v)
            for k, v in filtros.items() if v not in (None, "", [])}


# ----------------------------------------------------------------------------- ventas

AGRUP_VENTAS = ["tienda", "mes", "semana", "dia", "dia_semana", "categoria", "subcategoria", "producto", "canal"]
METRICAS_VENTAS = ["venta_neta_mxn", "unidades_netas", "descuento_mxn", "devoluciones_mxn",
                   "unidades_devueltas", "margen_estimado_mxn"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_TIEMPO = {"mes", "semana", "dia", "dia_semana"}


def consultar_ventas(d: Datos, tiendas=None, fecha_inicio=None, fecha_fin=None, categoria=None,
                     subcategoria=None, producto=None, canal=None, agrupar_por=None,
                     ordenar_por=None, orden="desc", top_n=None) -> Resultado:
    params = dict(tiendas=tiendas, fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, categoria=categoria,
                  subcategoria=subcategoria, producto=producto, canal=canal, agrupar_por=agrupar_por,
                  ordenar_por=ordenar_por, orden=orden, top_n=top_n)
    r = Resultado("consultar_ventas", params)
    ids = _tiendas(d, tiendas)
    agrup = _lista(agrupar_por)
    for a in agrup:
        if a not in AGRUP_VENTAS:
            raise ParametroInvalido("parametro_invalido", f"agrupar_por «{a}» no válido. Opciones: {AGRUP_VENTAS}.")
    if len(agrup) > 2:
        raise ParametroInvalido("parametro_invalido", "Se puede agrupar por máximo 2 dimensiones.")
    if ordenar_por not in (None, "") and ordenar_por not in METRICAS_VENTAS:
        raise ParametroInvalido("parametro_invalido", f"ordenar_por debe ser una de {METRICAS_VENTAS}.")
    top_n = _entero(top_n, "top_n", 1, 200)
    if (top_n or ordenar_por) and not agrup:
        raise ParametroInvalido("requiere_agrupacion",
                                "top_n y ordenar_por requieren agrupar_por (p. ej. 'producto' para un ranking de productos).")
    if canal not in (None, "") and canal not in ("Piso", "Ecommerce"):
        raise ParametroInvalido("parametro_invalido", "canal debe ser Piso o Ecommerce.")

    periodo = _periodo(r, fecha_inicio, fecha_fin)
    if periodo is None:
        return r
    fi, ff = periodo
    cat = _filtrar_catalogo(d, r, categoria, subcategoria, producto)
    if cat is None:
        return r

    supers = set(d.tiendas.loc[d.tiendas["formato"] == "Supermercado", "tienda_id"])
    if canal == "Ecommerce":
        if not set(ids) & supers:
            r.estado, r.codigo, r.tipo = "sin_datos", "sin_ecommerce", "sin_datos"
            r.mensaje = ("Las tiendas " + ", ".join(ids) + " son formato Mi Tienda y no tienen canal "
                         "Ecommerce (según el diccionario de datos, solo los Supermercados lo tienen).")
            return r
        if set(ids) - supers:
            r.avisar("ecommerce_solo_supermercado",
                     "Solo T01 y T02 (Supermercado) tienen Ecommerce; T03 y T04 no aportan a esta cifra.")

    v = d.ventas
    m = v["tienda_id"].isin(ids) & v["fecha"].between(fi, ff) & v["sku"].isin(cat["sku"])
    if canal:
        m &= v["canal"] == canal
    v = v[m].copy()

    filtros = _describe_filtros(tiendas=ids, periodo=f"{fi.date()} a {ff.date()}", categoria=categoria,
                                subcategoria=subcategoria, producto=producto, canal=canal)
    r.fuente = {"archivos": ["ventas.csv", "catalogo_productos.csv"], "filtros": filtros,
                "filas_usadas": int(len(v)),
                "calculo": "venta neta = suma de venta_neta_mxn (las devoluciones restan); "
                           "margen estimado = venta neta − unidades × costo_mxn del catálogo"}

    if v.empty:
        r.tipo = "total"
        r.totales = {k: 0.0 for k in METRICAS_VENTAS}
        r.avisar("sin_movimientos", "No hay ninguna venta registrada con esos filtros; en estos datos "
                 "los días sin venta no aparecen, así que equivale a cero ventas.")
        return r

    if v["sku"].nunique() > 1:
        r.avisar("unidades_mixtas", "Las unidades suman piezas, kilos y paquetes de productos distintos; "
                 "úsalas como referencia, no como volumen físico.")
    r.avisar("margen_estimado", "El margen es estimado: usa el costo de catálogo actual y no incluye mermas.")

    devol = v["unidades"] < 0
    v["_dev_mxn"] = (-v["venta_neta_mxn"]).where(devol, 0.0)
    v["_dev_u"] = (-v["unidades"]).where(devol, 0).astype(float)
    v["_costo"] = v["unidades"].astype(float) * v["costo_mxn"]
    v["_u"] = v["unidades"].astype(float)

    etiquetas = _etiqueta_tienda(d)
    claves = []
    for a in agrup:
        if a == "tienda":
            v["tienda"] = v["tienda_id"].map(etiquetas)
        elif a == "mes":
            v["mes"] = v["fecha"].dt.strftime("%Y-%m")
        elif a == "semana":
            v["semana"] = (v["fecha"] - pd.to_timedelta(v["fecha"].dt.weekday, unit="D")).dt.strftime("semana del %Y-%m-%d")
        elif a == "dia":
            v["dia"] = v["fecha"].dt.strftime("%Y-%m-%d")
        elif a == "dia_semana":
            v["dia_semana"] = pd.Categorical(v["fecha"].dt.weekday.map(dict(enumerate(DIAS))),
                                             categories=DIAS, ordered=True)
        elif a == "producto":
            v["producto"] = v["sku"] + " · " + v["nombre"]
        claves.append(a)

    def agregar(g):
        return pd.DataFrame({
            "venta_neta_mxn": g["venta_neta_mxn"].sum(),
            "unidades_netas": g["_u"].sum(),
            "descuento_mxn": g["descuento_mxn"].sum(),
            "devoluciones_mxn": g["_dev_mxn"].sum(),
            "unidades_devueltas": g["_dev_u"].sum(),
            "margen_estimado_mxn": g["venta_neta_mxn"].sum() - g["_costo"].sum(),
        })

    total = agregar(v.assign(_k=0).groupby("_k")).iloc[0]
    r.totales = {k: round(float(x), 2) for k, x in total.items()}
    r.totales["margen_estimado_pct"] = round(float(100 * total["margen_estimado_mxn"] / total["venta_neta_mxn"]), 2) \
        if total["venta_neta_mxn"] else None

    if not claves:
        r.tipo = "total"
        return r

    t = agregar(v.groupby(claves, observed=True)).reset_index()
    t["participacion_pct"] = (100 * t["venta_neta_mxn"] / total["venta_neta_mxn"]).round(2) \
        if total["venta_neta_mxn"] else None
    t["margen_estimado_pct"] = (100 * t["margen_estimado_mxn"] / t["venta_neta_mxn"]).where(t["venta_neta_mxn"] != 0).round(2)

    if len(claves) == 1 and claves[0] in _TIEMPO and claves[0] != "dia_semana":
        t = t.sort_values(claves[0])
        t["variacion_vs_anterior_pct"] = (100 * t["venta_neta_mxn"].pct_change()).round(2)
    if "semana" in claves:
        incompletas = [s for s in t["semana"].unique() if not _semana_completa(s, fi, ff)]
        if incompletas:
            r.avisar("semana_incompleta", "Semanas incompletas por el periodo de datos: " + ", ".join(incompletas) + ".")

    if ordenar_por:
        t = t.sort_values(ordenar_por, ascending=(orden == "asc"))
    elif not (set(claves) & _TIEMPO):
        t = t.sort_values("venta_neta_mxn", ascending=(orden == "asc"))
    else:
        t = t.sort_values(claves)
    r.totales["grupos_totales"] = int(len(t))
    if top_n:
        t = t.head(top_n)
    for col in METRICAS_VENTAS:
        t[col] = t[col].round(2)
    r.tabla = t.reset_index(drop=True)
    r.tipo = "agrupado"
    return r


def _semana_completa(etiqueta: str, fi, ff) -> bool:
    inicio = pd.Timestamp(etiqueta.replace("semana del ", ""))
    return inicio >= fi and inicio + timedelta(days=6) <= ff


# ----------------------------------------------------------------------------- inventario

FILTROS_INV = ["todos", "bajo_punto_reorden", "caduca_pronto"]
AGRUP_INV = ["tienda", "categoria", "subcategoria"]


def consultar_inventario(d: Datos, tiendas=None, categoria=None, subcategoria=None, producto=None,
                         filtro="todos", dias_caducidad=None, agrupar_por=None, top_n=None) -> Resultado:
    params = dict(tiendas=tiendas, categoria=categoria, subcategoria=subcategoria, producto=producto,
                  filtro=filtro, dias_caducidad=dias_caducidad, agrupar_por=agrupar_por, top_n=top_n)
    r = Resultado("consultar_inventario", params)
    ids = _tiendas(d, tiendas)
    filtro = filtro or "todos"
    if filtro not in FILTROS_INV:
        raise ParametroInvalido("parametro_invalido", f"filtro debe ser uno de {FILTROS_INV}.")
    dias_cad = _entero(dias_caducidad, "dias_caducidad", 0, 60, defecto=7)
    agrup = agrupar_por or None
    if agrup is not None and agrup not in AGRUP_INV:
        raise ParametroInvalido("parametro_invalido", f"agrupar_por debe ser uno de {AGRUP_INV}.")
    top_n = _entero(top_n, "top_n", 1, 500)
    cat = _filtrar_catalogo(d, r, categoria, subcategoria, producto)
    if cat is None:
        return r

    if producto and not cat.empty and (cat["estatus"] == "Descontinuado").all():
        f = cat.iloc[0]
        r.estado, r.codigo, r.tipo = "sin_datos", "producto_descontinuado", "sin_datos"
        r.mensaje = (f"{f['sku']} «{f['nombre']}» está descontinuado (último día de venta "
                     f"{f['fecha_baja'].date()}), por eso no tiene inventario."
                     + (f" Su sustituto es {f['sku_sustituto']}." if f["sku_sustituto"] else ""))
        return r

    inv = d.inventario[d.inventario["tienda_id"].isin(ids) & d.inventario["sku"].isin(cat["sku"])].copy()
    inv = inv.merge(d.catalogo[["sku", "nombre", "categoria", "subcategoria", "perecedero",
                                "costo_mxn", "precio_lista_mxn"]], on="sku", how="left", validate="many_to_one")

    # Venta promedio diaria de los últimos 28 días con datos (4 al 31 de agosto), ambos canales.
    ini28 = HASTA - timedelta(days=27)
    v28 = d.ventas[d.ventas["fecha"].between(ini28, HASTA)]
    vpd = (v28.groupby(["tienda_id", "sku"])["unidades"].sum().astype(float) / 28).rename("venta_diaria_prom_28d")
    inv = inv.merge(vpd.reset_index(), on=["tienda_id", "sku"], how="left")
    inv["venta_diaria_prom_28d"] = inv["venta_diaria_prom_28d"].fillna(0.0).round(2)
    inv["dias_cobertura_est"] = (inv["existencia"].astype(float) / inv["venta_diaria_prom_28d"]) \
        .where(inv["venta_diaria_prom_28d"] > 0).round(1)
    inv["faltante_para_reorden"] = (inv["punto_reorden"] - inv["existencia"]).clip(lower=0).astype(int)
    inv["bajo_punto_reorden"] = inv["existencia"] <= inv["punto_reorden"]
    inv["dias_para_caducar"] = (inv["fecha_caducidad_lote_proximo"] - CORTE).dt.days
    dias_antes = inv["categoria"].map(lambda c: 2 if c == "Lácteos" else 1)
    inv["fecha_retiro_politica"] = (inv["fecha_caducidad_lote_proximo"] - pd.to_timedelta(dias_antes, unit="D"))
    inv["valor_costo_mxn"] = (inv["existencia"].astype(float) * inv["costo_mxn"]).round(2)
    inv["valor_precio_lista_mxn"] = (inv["existencia"].astype(float) * inv["precio_lista_mxn"]).round(2)
    inv["tienda"] = inv["tienda_id"].map(_etiqueta_tienda(d))
    inv["producto"] = inv["sku"] + " · " + inv["nombre"]

    if filtro == "bajo_punto_reorden":
        inv = inv[inv["bajo_punto_reorden"]]
    elif filtro == "caduca_pronto":
        inv = inv[inv["dias_para_caducar"].notna() & (inv["dias_para_caducar"] <= dias_cad)]

    r.fuente = {"archivos": ["inventario.csv", "catalogo_productos.csv", "ventas.csv"],
                "filtros": _describe_filtros(tiendas=ids, categoria=categoria, subcategoria=subcategoria,
                                             producto=producto, filtro=filtro,
                                             dias_caducidad=dias_cad if filtro == "caduca_pronto" else None),
                "corte": config.FECHA_CORTE, "filas_usadas": int(len(inv)),
                "calculo": "bajo punto de reorden = existencia ≤ punto_reorden; días para caducar = "
                           "fecha_caducidad_lote_proximo − 2026-09-01; cobertura estimada = existencia ÷ "
                           "venta diaria promedio del 4 al 31 de agosto"}
    r.avisar("cobertura_estimada", "Los días de cobertura son una estimación: existencia entre la venta "
             "diaria promedio del 4 al 31 de agosto de 2026.")
    if inv["perecedero"].any() and filtro == "caduca_pronto":
        r.avisar("retiro_segun_politica",
                 "La fecha de retiro sigue POL-OPS-014 §5.1 (perecederos: un día antes de caducar) y §5.2 "
                 "(lácteos: dos días antes). Esa política dice aplicar a formato supermercado (§1.1); "
                 "para T03 y T04 (Mi Tienda) confírmalo con tu Gerencia Regional.")

    r.totales = {
        "productos": int(len(inv)),
        "productos_bajo_reorden": int(inv["bajo_punto_reorden"].sum()),
        "valor_costo_mxn": round(float(inv["valor_costo_mxn"].sum()), 2),
        "valor_precio_lista_mxn": round(float(inv["valor_precio_lista_mxn"].sum()), 2),
    }
    if inv.empty:
        r.tipo = "lista"
        r.tabla = inv[[]]
        r.avisar("sin_movimientos", "Ningún producto cumple ese filtro al corte del 1 de septiembre de 2026.")
        return r

    if agrup:
        if inv["sku"].nunique() > 1:
            r.avisar("unidades_mixtas", "La existencia suma piezas, kilos y paquetes de productos distintos; "
                     "el valor en pesos es más comparable.")
        t = inv.groupby(agrup).agg(
            productos=("sku", "count"),
            productos_bajo_reorden=("bajo_punto_reorden", "sum"),
            existencia_unidades=("existencia", "sum"),
            valor_costo_mxn=("valor_costo_mxn", "sum"),
            valor_precio_lista_mxn=("valor_precio_lista_mxn", "sum"),
        ).reset_index().sort_values("valor_costo_mxn", ascending=False)
        t["existencia_unidades"] = t["existencia_unidades"].astype(int)
        t["valor_costo_mxn"] = t["valor_costo_mxn"].round(2)
        t["valor_precio_lista_mxn"] = t["valor_precio_lista_mxn"].round(2)
        r.tabla, r.tipo = t.reset_index(drop=True), "agrupado"
        return r

    if filtro == "caduca_pronto":
        inv = inv.sort_values(["dias_para_caducar", "tienda_id", "sku"])
        cols = ["tienda", "producto", "categoria", "existencia", "fecha_caducidad_lote_proximo",
                "dias_para_caducar", "fecha_retiro_politica", "venta_diaria_prom_28d", "dias_cobertura_est"]
    elif filtro == "bajo_punto_reorden":
        inv = inv.sort_values(["dias_cobertura_est", "tienda_id"], na_position="last")
        cols = ["tienda", "producto", "categoria", "existencia", "punto_reorden", "faltante_para_reorden",
                "venta_diaria_prom_28d", "dias_cobertura_est", "fecha_ultimo_conteo"]
    else:
        inv = inv.sort_values(["tienda_id", "sku"])
        cols = ["tienda", "producto", "categoria", "existencia", "punto_reorden", "bajo_punto_reorden",
                "venta_diaria_prom_28d", "dias_cobertura_est", "fecha_caducidad_lote_proximo",
                "fecha_ultimo_conteo", "valor_costo_mxn"]
    t = inv[cols].copy()
    for c in t.columns:
        if str(t[c].dtype).startswith("datetime"):
            t[c] = t[c].dt.strftime("%Y-%m-%d").fillna("")
    if top_n:
        t = t.head(top_n)
    r.tabla, r.tipo = t.reset_index(drop=True), "lista"
    return r


# ----------------------------------------------------------------------------- tickets

AGRUP_TICKETS = ["tienda", "categoria", "prioridad", "estado", "mes", "titulo"]
LIMITE_LISTA = 100


def _coincide_texto(consulta: str, texto: str) -> bool:
    q = [t for t in re.findall(r"[a-z0-9]+", normalizar(consulta)) if t not in STOPWORDS and len(t) >= 3]
    palabras = re.findall(r"[a-z0-9]+", normalizar(texto))
    return bool(q) and all(_coincide(t, palabras) for t in q)


def consultar_tickets(d: Datos, tiendas=None, categoria=None, prioridad=None, estado=None,
                      fecha_inicio=None, fecha_fin=None, texto=None, agrupar_por=None,
                      vista="resumen", top_n=None) -> Resultado:
    params = dict(tiendas=tiendas, categoria=categoria, prioridad=prioridad, estado=estado,
                  fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, texto=texto, agrupar_por=agrupar_por,
                  vista=vista, top_n=top_n)
    r = Resultado("consultar_tickets", params)
    ids = _tiendas(d, tiendas)
    cats = _lista(categoria)
    for c in cats:
        if c not in CATEGORIAS_TICKET:
            raise ParametroInvalido("parametro_invalido", f"categoría de ticket «{c}» no válida: {CATEGORIAS_TICKET}.")
    prios = []
    for p in _lista(prioridad):
        match = [x for x in PRIORIDADES if normalizar(x) == normalizar(str(p))]
        if not match:
            raise ParametroInvalido("parametro_invalido", f"prioridad «{p}» no válida: {PRIORIDADES}.")
        prios.append(match[0])
    estados = []
    for e in _lista(estado):
        if normalizar(str(e)) in ("pendiente", "pendientes", "abiertos"):
            estados += ["Abierto", "En proceso"]
            continue
        match = [x for x in ESTADOS_TICKET if normalizar(x) == normalizar(str(e))]
        if not match:
            raise ParametroInvalido("parametro_invalido", f"estado «{e}» no válido: {ESTADOS_TICKET} o 'pendientes'.")
        estados.append(match[0])
    agrup = agrupar_por or None
    if agrup is not None and agrup not in AGRUP_TICKETS:
        raise ParametroInvalido("parametro_invalido", f"agrupar_por debe ser uno de {AGRUP_TICKETS}.")
    if vista not in (None, "", "resumen", "lista"):
        raise ParametroInvalido("parametro_invalido", "vista debe ser 'resumen' o 'lista'.")
    top_n = _entero(top_n, "top_n", 1, LIMITE_LISTA)

    periodo = _periodo(r, fecha_inicio, fecha_fin)
    if periodo is None:
        return r
    fi, ff = periodo
    tk = d.tickets
    m = tk["tienda_id"].isin(ids) & tk["fecha_creacion"].dt.normalize().between(fi, ff)
    if cats:
        m &= tk["categoria"].isin(cats)
    if prios:
        m &= tk["prioridad"].isin(prios)
    if estados:
        m &= tk["estado"].isin(estados)
    tk = tk[m].copy()
    if texto:
        tk = tk[(tk["titulo"] + " " + tk["descripcion"]).map(lambda s: _coincide_texto(str(texto), s))]

    tk["pendiente"] = tk["estado"].isin(["Abierto", "En proceso"])
    tk["horas_resolucion"] = ((tk["fecha_cierre"] - tk["fecha_creacion"]).dt.total_seconds() / 3600).round(1)
    tk["dias_abierto_al_corte"] = ((CORTE - tk["fecha_creacion"]).dt.total_seconds() / 86400).round(1) \
        .where(tk["pendiente"])
    tk["tienda"] = tk["tienda_id"].map(_etiqueta_tienda(d))

    r.fuente = {"archivos": ["tickets_mesa_servicio.csv"],
                "filtros": _describe_filtros(tiendas=ids, periodo=f"{fi.date()} a {ff.date()}", categoria=cats,
                                             prioridad=prios, estado=estados, texto=texto),
                "filas_usadas": int(len(tk)),
                "calculo": "horas de resolución = fecha_cierre − fecha_creacion (horas naturales, no hábiles); "
                           "pendientes = estado Abierto o En proceso al corte"}
    r.totales = {
        "tickets": int(len(tk)),
        "pendientes": int(tk["pendiente"].sum()),
        "resueltos_o_cerrados": int((~tk["pendiente"]).sum()),
        "horas_resolucion_mediana": round(float(tk["horas_resolucion"].median()), 1) if tk["horas_resolucion"].notna().any() else None,
        "horas_resolucion_promedio": round(float(tk["horas_resolucion"].mean()), 1) if tk["horas_resolucion"].notna().any() else None,
    }
    if tk.empty:
        r.tipo = "total"
        r.avisar("sin_movimientos", "No hay tickets con esos filtros.")
        return r

    if vista == "lista":
        orden_prio = {p: i for i, p in enumerate(reversed(PRIORIDADES))}
        tk = tk.assign(_p=tk["prioridad"].map(orden_prio)).sort_values(["_p", "fecha_creacion"], ascending=[True, False])
        t = tk[["ticket_id", "fecha_creacion", "tienda", "categoria", "prioridad", "estado", "titulo",
                "descripcion", "fecha_cierre", "horas_resolucion", "dias_abierto_al_corte"]].copy()
        t["ticket_id"] = t["ticket_id"].astype(int)
        t["fecha_creacion"] = t["fecha_creacion"].dt.strftime("%Y-%m-%d %H:%M")
        t["fecha_cierre"] = t["fecha_cierre"].dt.strftime("%Y-%m-%d %H:%M").fillna("")
        limite = top_n or LIMITE_LISTA
        if len(t) > limite:
            r.avisar("lista_recortada", f"Se muestran {limite} de {len(t)} tickets (los de mayor prioridad y más recientes).")
            t = t.head(limite)
        r.tabla, r.tipo = t.reset_index(drop=True), "lista"
        return r

    if agrup:
        if agrup == "mes":
            tk["mes"] = tk["fecha_creacion"].dt.strftime("%Y-%m")
        clave = agrup
        if agrup == "titulo":
            tk["_tn"] = tk["titulo"].map(lambda s: normalizar(s).strip())
            nombre = tk.groupby("_tn")["titulo"].agg(lambda s: s.value_counts().index[0])
            tk["titulo"] = tk["_tn"].map(nombre)
        t = tk.groupby(clave).agg(
            tickets=("ticket_id", "count"),
            pendientes=("pendiente", "sum"),
            horas_resolucion_mediana=("horas_resolucion", "median"),
            horas_resolucion_promedio=("horas_resolucion", "mean"),
        ).reset_index()
        t["pendientes"] = t["pendientes"].astype(int)
        t["horas_resolucion_mediana"] = t["horas_resolucion_mediana"].round(1)
        t["horas_resolucion_promedio"] = t["horas_resolucion_promedio"].round(1)
        t["participacion_pct"] = (100 * t["tickets"] / len(tk)).round(2)
        t = t.sort_values(clave if agrup == "mes" else "tickets", ascending=(agrup == "mes"))
        r.totales["grupos_totales"] = int(len(t))
        if top_n:
            t = t.head(top_n)
        r.tabla, r.tipo = t.reset_index(drop=True), "agrupado"
        return r

    r.tipo = "total"
    return r


# ----------------------------------------------------------------------------- otros

def info_tiendas(d: Datos, tiendas=None) -> Resultado:
    r = Resultado("info_tiendas", {"tiendas": tiendas})
    ids = _tiendas(d, tiendas)
    t = d.tiendas[d.tiendas["tienda_id"].isin(ids)].copy()
    t["fecha_apertura"] = t["fecha_apertura"].dt.strftime("%Y-%m-%d")
    t["canal_ecommerce"] = t["formato"].eq("Supermercado").map({True: "Sí", False: "No"})
    r.tabla, r.tipo = t.reset_index(drop=True), "lista"
    r.totales = {"tiendas": int(len(t))}
    r.fuente = {"archivos": ["tiendas.csv"], "filtros": _describe_filtros(tiendas=ids), "filas_usadas": int(len(t))}
    return r


def consultar_catalogo(d: Datos, categoria=None, subcategoria=None, producto=None, estatus=None,
                       perecedero=None, top_n=None) -> Resultado:
    params = dict(categoria=categoria, subcategoria=subcategoria, producto=producto, estatus=estatus,
                  perecedero=perecedero, top_n=top_n)
    r = Resultado("consultar_catalogo", params)
    top_n = _entero(top_n, "top_n", 1, 200)
    if estatus not in (None, "", "Activo", "Descontinuado"):
        raise ParametroInvalido("parametro_invalido", "estatus debe ser Activo o Descontinuado.")
    cat = _filtrar_catalogo(d, r, categoria, subcategoria, producto)
    if cat is None:
        return r
    if estatus:
        cat = cat[cat["estatus"] == estatus]
    if perecedero is not None and perecedero != "":
        cat = cat[cat["perecedero"] == bool(perecedero)]
    t = cat.copy()
    t["margen_lista_pct"] = (100 * (t["precio_lista_mxn"] - t["costo_mxn"]) / t["precio_lista_mxn"]).round(2)
    t["perecedero"] = t["perecedero"].map({True: "Sí", False: "No"})
    for c in ("fecha_alta", "fecha_baja"):
        t[c] = t[c].dt.strftime("%Y-%m-%d").fillna("")
    t = t[["sku", "nombre", "categoria", "subcategoria", "perecedero", "vida_util_dias", "precio_lista_mxn",
           "costo_mxn", "margen_lista_pct", "proveedor_id", "estatus", "fecha_alta", "fecha_baja", "sku_sustituto"]]
    r.totales = {"productos": int(len(t))}
    if top_n:
        t = t.head(top_n)
    r.tabla, r.tipo = t.reset_index(drop=True), "lista"
    r.fuente = {"archivos": ["catalogo_productos.csv"],
                "filtros": _describe_filtros(categoria=categoria, subcategoria=subcategoria, producto=producto,
                                             estatus=estatus, perecedero=perecedero),
                "filas_usadas": int(len(t)),
                "calculo": "margen de lista = (precio_lista − costo) ÷ precio_lista"}
    if t.empty:
        r.avisar("sin_movimientos", "Ningún producto del catálogo cumple esos filtros.")
    return r


def buscar_politicas(indice, consulta, documento=None) -> Resultado:
    r = Resultado("buscar_politicas", {"consulta": consulta, "documento": documento})
    if not consulta or not str(consulta).strip():
        raise ParametroInvalido("parametro_invalido", "La consulta de políticas está vacía.")
    resultados = indice.buscar(str(consulta), k=8 if documento else 4)
    if documento:
        resultados = [(s, p) for s, p in resultados if s.documento == documento][:4]
    r.fuente = {"archivos": sorted({d["archivo"] for d in indice.documentos}), "consulta": consulta}
    if not resultados:
        r.estado, r.codigo, r.tipo = "sin_datos", "politica_no_encontrada", "sin_datos"
        r.mensaje = "No encontré nada sobre eso en las 4 políticas que tengo."
        return r
    r.secciones, r.tipo = agregar_secciones_padre(indice, resultados), "politicas"
    return r


MAX_SECCIONES = 6


def agregar_secciones_padre(indice, resultados: list) -> list:
    """Agrega la sección padre (3) justo después de cada subsección recuperada (3.2).

    Las subsecciones suelen depender de su padre: PRO-SAC-021 §3.2 ("Notas sobre electrodomésticos")
    no repite el plazo, que está en la tabla de §3. Sin el padre, el modelo solo ve la FAQ (15 días)
    y no el procedimiento que prevalece (30 días naturales)."""
    por_id = {(s.documento, s.seccion): s for s in indice.secciones}
    salida, vistos = [], set()
    for s, p in resultados:
        grupo = [s]
        if "." in s.seccion:
            padre = por_id.get((s.documento, s.seccion.rsplit(".", 1)[0]))
            if padre is not None:
                grupo.append(padre)
        for sec in grupo:
            if (sec.documento, sec.seccion) not in vistos:
                vistos.add((sec.documento, sec.seccion))
                salida.append((sec, p))
    return salida[:MAX_SECCIONES]


_TEMAS_OMITIDOS = {"Objetivo", "Presentación", "Control de cambios"}


def _temas_de_documento(indice, codigo: str) -> list[str]:
    """Temas de primer nivel en orden: el título de las secciones N y el título padre de las N.M y Pn
    (así aparecen también las secciones que solo son encabezado, como «Reglas de retiro de anaquel»)."""
    temas = []
    for s in indice.secciones:
        if s.documento != codigo:
            continue
        primer_nivel = "." not in s.seccion and not s.seccion.startswith("P")
        tema = s.titulo if primer_nivel else (s.titulo_padre or "")
        if tema and tema not in temas and tema not in _TEMAS_OMITIDOS:
            temas.append(tema)
    return temas


TEMAS_CAPACIDADES = ["general", "politicas", "tiendas", "catalogo", "ventas", "inventario", "tickets", "preguntas"]

# Archivos en los que se basa cada tema (para la línea de fuente).
_ARCHIVOS_TEMA = {"tiendas": ["tiendas"], "catalogo": ["catalogo"], "ventas": ["ventas", "tiendas"],
                  "inventario": ["inventario"], "tickets": ["tickets"]}


def describir_capacidades(d: Datos, indice, tema="general") -> Resultado:
    """Qué información tiene el asistente, en general o sobre un tema. La escribe el código (fechas,
    conteos, nombres), no el modelo; al modelo no se le envía nada de esto (para_llm no manda totales)."""
    tema = tema or "general"
    if tema not in TEMAS_CAPACIDADES:
        raise ParametroInvalido("parametro_invalido", f"tema debe ser uno de: {', '.join(TEMAS_CAPACIDADES)}.")
    from .ejemplos import EJEMPLOS  # import local: ejemplos no depende de nada, pero evita ciclos futuros

    r = Resultado("describir_capacidades", {"tema": tema}, tipo="capacidades")
    cat = d.catalogo
    r.totales = {
        "tema": tema,
        "filas": dict(d.resumen["filas"]),
        "ventas_desde": config.VENTAS_DESDE, "ventas_hasta": config.VENTAS_HASTA,
        "fecha_corte": config.FECHA_CORTE,
        "tiendas": [(f.tienda_id, f.nombre, f.ciudad, f.formato, f.formato == "Supermercado")
                    for f in d.tiendas.itertuples()],
        "politicas": [
            {"codigo": doc["codigo"], "titulo": doc["titulo"], "version": doc["version"], "vigencia": doc["vigencia"],
             "secciones": _temas_de_documento(indice, doc["codigo"]),
             "preguntas_faq": sum(1 for s in indice.secciones
                                  if s.documento == doc["codigo"] and s.seccion.startswith("P"))}
            for doc in indice.documentos],
        "catalogo": [(c, sorted(g["subcategoria"].unique()), int(len(g)))
                     for c, g in cat.groupby("categoria", sort=False)],
        "estatus": {e: int((cat["estatus"] == e).sum()) for e in ESTATUS_PRODUCTO},
        "metricas_ventas": METRICAS_VENTAS, "agrupaciones_ventas": AGRUP_VENTAS, "canales": CANALES,
        "filtros_inventario": FILTROS_INV, "agrupaciones_inventario": AGRUP_INV,
        "categorias_ticket": CATEGORIAS_TICKET, "prioridades": PRIORIDADES, "estados_ticket": ESTADOS_TICKET,
        "agrupaciones_tickets": AGRUP_TICKETS,
        "ejemplos": list(EJEMPLOS),
    }
    if tema == "politicas":
        archivos = sorted(doc["archivo"] for doc in indice.documentos)
    elif tema in _ARCHIVOS_TEMA:
        archivos = [ARCHIVOS_CSV[k] for k in _ARCHIVOS_TEMA[tema]]
    else:
        archivos = list(ARCHIVOS_CSV.values()) + sorted(doc["archivo"] for doc in indice.documentos)
    r.fuente = {"archivos": archivos}
    return r


def declarar_sin_informacion(tema="", motivo="otro") -> Resultado:
    motivo = motivo if motivo in MOTIVOS_SIN_INFO else "otro"
    r = Resultado("declarar_sin_informacion", {"tema": tema, "motivo": motivo},
                  estado="sin_datos", codigo="sin_informacion", tipo="sin_informacion")
    r.mensaje = MOTIVOS_SIN_INFO[motivo]
    return r


HERRAMIENTAS = {
    "consultar_ventas": consultar_ventas,
    "consultar_inventario": consultar_inventario,
    "consultar_tickets": consultar_tickets,
    "info_tiendas": info_tiendas,
    "consultar_catalogo": consultar_catalogo,
}


def ejecutar(nombre: str, args: dict, datos: Datos, indice) -> Resultado:
    """Ejecuta una herramienta con argumentos del LLM. Nunca lanza excepción hacia arriba."""
    args = dict(args or {})
    try:
        if nombre == "buscar_politicas":
            return buscar_politicas(indice, args.get("consulta"), args.get("documento"))
        if nombre == "declarar_sin_informacion":
            return declarar_sin_informacion(args.get("tema", ""), args.get("motivo", "otro"))
        if nombre == "describir_capacidades":
            return describir_capacidades(datos, indice, args.get("tema", "general"))
        if nombre not in HERRAMIENTAS:
            return Resultado(nombre, args, estado="parametro_invalido", codigo="parametro_invalido",
                             tipo="sin_datos", mensaje=f"La herramienta {nombre} no existe.")
        return HERRAMIENTAS[nombre](datos, **args)
    except ParametroInvalido as e:
        return Resultado(nombre, args, estado="parametro_invalido", codigo=e.codigo, tipo="sin_datos",
                         mensaje=e.mensaje)
    except TypeError as e:  # argumento desconocido
        return Resultado(nombre, args, estado="parametro_invalido", codigo="parametro_invalido",
                         tipo="sin_datos", mensaje=f"Parámetros no válidos: {e}")
    except Exception as e:  # noqa: BLE001 — se reporta, nunca se inventa
        return Resultado(nombre, args, estado="error", codigo="error_interno", tipo="sin_datos",
                         mensaje=f"Ocurrió un error interno al consultar ({type(e).__name__}). No muestro cifras para no darte un dato incorrecto.")
