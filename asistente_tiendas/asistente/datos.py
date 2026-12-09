"""Carga de datos en modo solo lectura y validación de integridad.

Reglas:
- Ningún código escribe en datos/.
- Todo se lee como texto y se convierte de forma explícita; si una conversión falla, es un error.
- No se deduplican ni se descartan filas. Las devoluciones (unidades negativas) se conservan.
- Si una validación bloqueante falla, se lanza ErrorIntegridad y la app no responde con esos datos.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import config

ARCHIVOS_CSV = {
    "tiendas": "tiendas.csv",
    "catalogo": "catalogo_productos.csv",
    "ventas": "ventas.csv",
    "inventario": "inventario.csv",
    "tickets": "tickets_mesa_servicio.csv",
}

# Columnas y número de filas según datos/diccionario_datos.md.
COLUMNAS = {
    "tiendas": ["tienda_id", "nombre", "ciudad", "estado", "formato", "m2", "fecha_apertura"],
    "catalogo": ["sku", "nombre", "categoria", "subcategoria", "perecedero", "vida_util_dias",
                 "precio_lista_mxn", "costo_mxn", "proveedor_id", "estatus", "fecha_alta",
                 "fecha_baja", "sku_sustituto"],
    "ventas": ["fecha", "tienda_id", "sku", "unidades", "venta_neta_mxn", "descuento_mxn", "canal"],
    "inventario": ["tienda_id", "sku", "existencia", "punto_reorden", "fecha_ultimo_conteo",
                   "fecha_caducidad_lote_proximo"],
    "tickets": ["ticket_id", "fecha_creacion", "tienda_id", "categoria", "prioridad", "estado",
                "titulo", "descripcion", "fecha_cierre"],
}
FILAS_ESPERADAS = {"tiendas": 4, "catalogo": 121, "ventas": 41859, "inventario": 480, "tickets": 285}

CATEGORIAS_PRODUCTO = ["Lácteos", "Panadería", "Carnes", "Frutas y verduras", "Abarrotes",
                       "Bebidas", "Limpieza", "Cuidado personal"]
CANALES = ["Piso", "Ecommerce"]
FORMATOS = ["Supermercado", "Mi Tienda"]
ESTATUS_PRODUCTO = ["Activo", "Descontinuado"]
CATEGORIAS_TICKET = ["TI", "Mantenimiento", "RH", "Inventario", "Cajas"]
PRIORIDADES = ["Baja", "Media", "Alta", "Crítica"]
ESTADOS_TICKET = ["Abierto", "En proceso", "Resuelto", "Cerrado"]


class ErrorIntegridad(Exception):
    def __init__(self, problemas: list[str]):
        self.problemas = problemas
        super().__init__("Validación de datos fallida:\n- " + "\n- ".join(problemas))


@dataclass
class Datos:
    tiendas: pd.DataFrame
    catalogo: pd.DataFrame
    ventas: pd.DataFrame          # incluye columnas del catálogo (nombre, categoria, subcategoria)
    inventario: pd.DataFrame
    tickets: pd.DataFrame
    advertencias: list[str] = field(default_factory=list)
    resumen: dict = field(default_factory=dict)


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def _leer_csv(ruta: Path) -> pd.DataFrame:
    # Todo como texto y sin convertir "NA"/"null" en vacíos: nada se pierde al leer.
    return pd.read_csv(ruta, dtype=str, keep_default_na=False, na_filter=False, encoding="utf-8")


class _Validador:
    def __init__(self):
        self.problemas: list[str] = []
        self.advertencias: list[str] = []

    def exigir(self, condicion: bool, mensaje: str):
        if not condicion:
            self.problemas.append(mensaje)

    def advertir(self, condicion: bool, mensaje: str):
        if not condicion:
            self.advertencias.append(mensaje)

    def numero(self, df, tabla, col, entero=False, opcional=False):
        crudo = df[col]
        vacios = crudo.str.strip() == ""
        if not opcional:
            self.exigir(not vacios.any(), f"{tabla}.{col}: {int(vacios.sum())} valores vacíos")
        valores = pd.to_numeric(crudo.where(~vacios), errors="coerce")
        malos = valores.isna() & ~vacios
        self.exigir(not malos.any(),
                    f"{tabla}.{col}: {int(malos.sum())} valores no numéricos (p. ej. {crudo[malos].head(3).tolist()})")
        if entero and not malos.any():
            no_enteros = valores.notna() & (valores % 1 != 0)
            self.exigir(not no_enteros.any(), f"{tabla}.{col}: {int(no_enteros.sum())} valores no enteros")
            return valores.astype("Int64")
        return valores

    def fecha(self, df, tabla, col, formato, opcional=False):
        crudo = df[col]
        vacios = crudo.str.strip() == ""
        if not opcional:
            self.exigir(not vacios.any(), f"{tabla}.{col}: {int(vacios.sum())} fechas vacías")
        valores = pd.to_datetime(crudo.where(~vacios), format=formato, errors="coerce")
        malas = valores.isna() & ~vacios
        self.exigir(not malas.any(),
                    f"{tabla}.{col}: {int(malas.sum())} fechas con formato inválido (p. ej. {crudo[malas].head(3).tolist()})")
        return valores

    def dominio(self, df, tabla, col, permitidos):
        fuera = ~df[col].isin(permitidos)
        self.exigir(not fuera.any(),
                    f"{tabla}.{col}: valores fuera de dominio {sorted(df.loc[fuera, col].unique().tolist())[:5]}")

    def unico(self, df, tabla, cols):
        dup = df.duplicated(subset=cols, keep=False)
        self.exigir(not dup.any(), f"{tabla}: {int(dup.sum())} filas con llave repetida {cols}")


def cargar_datos(dir_datos: Path = config.DIR_DATOS, manifest: Path | None = config.MANIFEST) -> Datos:
    v = _Validador()

    # 1. Archivos presentes y sin modificar (SHA-256 contra el manifiesto).
    if manifest is not None:
        if not manifest.exists():
            raise ErrorIntegridad([f"No existe el manifiesto {manifest.name}"])
        esperado = json.loads(manifest.read_text(encoding="utf-8"))["archivos"]
        for nombre, info in esperado.items():
            if not nombre.endswith(".csv"):
                continue
            ruta = dir_datos / nombre
            if not ruta.exists():
                v.exigir(False, f"Falta el archivo {nombre}")
            else:
                v.exigir(sha256(ruta) == info["sha256"],
                         f"{nombre}: el contenido no coincide con el original (SHA-256 distinto)")
    if v.problemas:
        raise ErrorIntegridad(v.problemas)

    crudos = {clave: _leer_csv(dir_datos / archivo) for clave, archivo in ARCHIVOS_CSV.items()}

    # 2. Estructura: columnas exactas y número de filas del diccionario.
    for clave, df in crudos.items():
        v.exigir(list(df.columns) == COLUMNAS[clave],
                 f"{ARCHIVOS_CSV[clave]}: columnas {list(df.columns)} distintas a las del diccionario")
        v.exigir(len(df) == FILAS_ESPERADAS[clave],
                 f"{ARCHIVOS_CSV[clave]}: {len(df)} filas; el diccionario indica {FILAS_ESPERADAS[clave]}")
    if v.problemas:
        raise ErrorIntegridad(v.problemas)

    # 3. Tipos.
    t = crudos["tiendas"].copy()
    t["m2"] = v.numero(t, "tiendas", "m2", entero=True)
    t["fecha_apertura"] = v.fecha(t, "tiendas", "fecha_apertura", "%Y-%m-%d")

    c = crudos["catalogo"].copy()
    c["vida_util_dias"] = v.numero(c, "catalogo", "vida_util_dias", entero=True)
    c["precio_lista_mxn"] = v.numero(c, "catalogo", "precio_lista_mxn")
    c["costo_mxn"] = v.numero(c, "catalogo", "costo_mxn")
    v.dominio(c, "catalogo", "perecedero", ["True", "False"])
    c["perecedero"] = c["perecedero"] == "True"
    c["fecha_alta"] = v.fecha(c, "catalogo", "fecha_alta", "%Y-%m-%d")
    c["fecha_baja"] = v.fecha(c, "catalogo", "fecha_baja", "%Y-%m-%d", opcional=True)

    ve = crudos["ventas"].copy()
    ve["fecha"] = v.fecha(ve, "ventas", "fecha", "%Y-%m-%d")
    ve["unidades"] = v.numero(ve, "ventas", "unidades", entero=True)
    ve["venta_neta_mxn"] = v.numero(ve, "ventas", "venta_neta_mxn")
    ve["descuento_mxn"] = v.numero(ve, "ventas", "descuento_mxn")

    inv = crudos["inventario"].copy()
    inv["existencia"] = v.numero(inv, "inventario", "existencia", entero=True)
    inv["punto_reorden"] = v.numero(inv, "inventario", "punto_reorden", entero=True)
    inv["fecha_ultimo_conteo"] = v.fecha(inv, "inventario", "fecha_ultimo_conteo", "%Y-%m-%d")
    inv["fecha_caducidad_lote_proximo"] = v.fecha(inv, "inventario", "fecha_caducidad_lote_proximo",
                                                  "%Y-%m-%d", opcional=True)

    tk = crudos["tickets"].copy()
    tk["ticket_id"] = v.numero(tk, "tickets", "ticket_id", entero=True)
    tk["fecha_creacion"] = v.fecha(tk, "tickets", "fecha_creacion", "%Y-%m-%d %H:%M")
    tk["fecha_cierre"] = v.fecha(tk, "tickets", "fecha_cierre", "%Y-%m-%d %H:%M", opcional=True)
    if v.problemas:
        raise ErrorIntegridad(v.problemas)

    # 4. Dominios, llaves y relaciones.
    v.dominio(t, "tiendas", "formato", FORMATOS)
    v.unico(t, "tiendas", ["tienda_id"])
    v.dominio(c, "catalogo", "categoria", CATEGORIAS_PRODUCTO)
    v.dominio(c, "catalogo", "estatus", ESTATUS_PRODUCTO)
    v.unico(c, "catalogo", ["sku"])
    sustitutos = c.loc[c["sku_sustituto"] != "", "sku_sustituto"]
    v.exigir(sustitutos.isin(c["sku"]).all(), "catalogo.sku_sustituto apunta a SKUs inexistentes")

    tiendas_validas = set(t["tienda_id"])
    for nombre, df in (("ventas", ve), ("inventario", inv), ("tickets", tk)):
        v.dominio(df, nombre, "tienda_id", tiendas_validas)
    for nombre, df in (("ventas", ve), ("inventario", inv)):
        v.dominio(df, nombre, "sku", set(c["sku"]))
    v.dominio(ve, "ventas", "canal", CANALES)
    v.dominio(tk, "tickets", "categoria", CATEGORIAS_TICKET)
    v.dominio(tk, "tickets", "prioridad", PRIORIDADES)
    v.dominio(tk, "tickets", "estado", ESTADOS_TICKET)
    v.unico(inv, "inventario", ["tienda_id", "sku"])
    v.unico(tk, "tickets", ["ticket_id"])
    # Una fila por día/tienda/SKU/canal y signo (venta o devolución), según el diccionario.
    ve["_signo"] = (ve["unidades"] < 0).map({True: "devolucion", False: "venta"})
    v.unico(ve, "ventas", ["fecha", "tienda_id", "sku", "canal", "_signo"])
    ve = ve.drop(columns="_signo")
    if v.problemas:
        raise ErrorIntegridad(v.problemas)

    # 5. Reglas de negocio del diccionario.
    v.exigir(ve["fecha"].min() >= pd.Timestamp(config.VENTAS_DESDE)
             and ve["fecha"].max() <= pd.Timestamp(config.VENTAS_HASTA),
             "ventas: hay fechas fuera del periodo documentado")
    v.exigir((ve["unidades"] != 0).all(), "ventas: hay filas con cero unidades")
    sin_ecommerce = set(t.loc[t["formato"] != "Supermercado", "tienda_id"])
    v.exigir(not ((ve["canal"] == "Ecommerce") & ve["tienda_id"].isin(sin_ecommerce)).any(),
             "ventas: hay ventas Ecommerce en tiendas que no son Supermercado")
    v.exigir((inv["existencia"] >= 0).all(), "inventario: existencias negativas")
    activos = set(c.loc[c["estatus"] == "Activo", "sku"])
    v.exigir(inv["sku"].isin(activos).all(), "inventario: incluye SKUs no activos")
    perec = inv["sku"].map(c.set_index("sku")["perecedero"])
    v.exigir((inv.loc[perec, "fecha_caducidad_lote_proximo"].notna()).all(),
             "inventario: perecederos sin fecha de caducidad")
    v.exigir((inv.loc[~perec, "fecha_caducidad_lote_proximo"].isna()).all(),
             "inventario: no perecederos con fecha de caducidad")
    cerrados = tk["estado"].isin(["Resuelto", "Cerrado"])
    v.exigir(tk.loc[cerrados, "fecha_cierre"].notna().all(), "tickets: cerrados sin fecha de cierre")
    v.exigir(tk.loc[~cerrados, "fecha_cierre"].isna().all(), "tickets: abiertos con fecha de cierre")
    con_cierre = tk["fecha_cierre"].notna()
    v.exigir((tk.loc[con_cierre, "fecha_cierre"] >= tk.loc[con_cierre, "fecha_creacion"]).all(),
             "tickets: fecha de cierre anterior a la de creación")
    if v.problemas:
        raise ErrorIntegridad(v.problemas)

    # Advertencias no bloqueantes (se informan, no se corrigen).
    precio = ve["sku"].map(c.set_index("sku")["precio_lista_mxn"])
    esperado = (ve["unidades"].astype(float) * precio - ve["descuento_mxn"]).round(2)
    difiere = (esperado - ve["venta_neta_mxn"]).abs() > 0.01
    v.advertir(not difiere.any(),
               f"ventas: {int(difiere.sum())} filas donde venta_neta ≠ unidades × precio − descuento")
    baja = ve["sku"].map(c.set_index("sku")["fecha_baja"])
    v.advertir(not (baja.notna() & (ve["fecha"] > baja)).any(),
               "ventas: hay ventas de SKUs después de su fecha de baja")

    # 6. Enriquecer ventas con el catálogo sin perder ni duplicar filas.
    filas_antes, total_antes = len(ve), ve["venta_neta_mxn"].sum()
    ve = ve.merge(c[["sku", "nombre", "categoria", "subcategoria", "costo_mxn"]], on="sku",
                  how="left", validate="many_to_one")
    if len(ve) != filas_antes or abs(ve["venta_neta_mxn"].sum() - total_antes) > 0.005:
        raise ErrorIntegridad(["ventas: la unión con el catálogo alteró el número de filas o el total"])

    resumen = {
        "filas": {k: len(df) for k, df in crudos.items()},
        "periodo_ventas": f"{config.VENTAS_DESDE} a {config.VENTAS_HASTA}",
        "corte_inventario": config.FECHA_CORTE,
        "venta_neta_total_mxn": round(float(ve["venta_neta_mxn"].sum()), 2),
        "filas_devolucion": int((ve["unidades"] < 0).sum()),
    }
    return Datos(tiendas=t, catalogo=c, ventas=ve, inventario=inv, tickets=tk,
                 advertencias=v.advertencias, resumen=resumen)
