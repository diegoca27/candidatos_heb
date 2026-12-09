"""Valores esperados para la evaluación, calculados SIN pandas ni el código del asistente.

Se usa la librería estándar (csv + Decimal) para que la evaluación no se valide a sí misma.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "datos"


def _leer(nombre):
    with open(DATOS / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def calcular() -> dict[str, float]:
    ventas = _leer("ventas.csv")
    cat = {r["sku"]: r for r in _leer("catalogo_productos.csv")}
    inv = _leer("inventario.csv")
    tk = _leer("tickets_mesa_servicio.csv")
    e: dict[str, float] = {}

    def vn(filtro):
        return float(sum(Decimal(r["venta_neta_mxn"]) for r in ventas if filtro(r)))

    def un(filtro):
        return float(sum(int(r["unidades"]) for r in ventas if filtro(r)))

    e["venta_total"] = vn(lambda r: True)
    for t in ("T01", "T02", "T03", "T04"):
        for mes in ("06", "07", "08"):
            e[f"venta_{t}_2026-{mes}"] = vn(lambda r, t=t, mes=mes: r["tienda_id"] == t and r["fecha"][5:7] == mes)
    for mes in ("06", "07", "08"):
        e[f"venta_mes_2026-{mes}"] = vn(lambda r, mes=mes: r["fecha"][5:7] == mes)
    e["venta_ecommerce"] = vn(lambda r: r["canal"] == "Ecommerce")
    e["devoluciones_mxn"] = -vn(lambda r: int(r["unidades"]) < 0)
    e["venta_T01_semana_2026-08-24"] = vn(lambda r: r["tienda_id"] == "T01" and "2026-08-24" <= r["fecha"] <= "2026-08-30")
    e["venta_lacteos_T04"] = vn(lambda r: r["tienda_id"] == "T04" and cat[r["sku"]]["categoria"] == "Lácteos")
    e["venta_leche_entera"] = vn(lambda r: r["sku"] in ("SKU-1001", "SKU-1121"))
    for mes in ("06", "07", "08"):
        e[f"venta_leche_entera_2026-{mes}"] = vn(
            lambda r, mes=mes: r["sku"] in ("SKU-1001", "SKU-1121") and r["fecha"][5:7] == mes)
    e["venta_subcat_leche"] = vn(lambda r: cat[r["sku"]]["subcategoria"] == "Leche")
    e["unidades_yogur_fresa_T03_junio"] = un(lambda r: r["sku"] == "SKU-1005" and r["tienda_id"] == "T03" and r["fecha"][5:7] == "06")

    por_cat = defaultdict(Decimal)
    por_sku = defaultdict(Decimal)
    for r in ventas:
        por_cat[cat[r["sku"]]["categoria"]] += Decimal(r["venta_neta_mxn"])
        por_sku[r["sku"]] += Decimal(r["venta_neta_mxn"])
    e["venta_categoria_top"] = float(max(por_cat.values()))
    e["venta_producto_top"] = float(max(por_sku.values()))

    e["inv_bajo_reorden"] = float(sum(1 for r in inv if int(r["existencia"]) <= int(r["punto_reorden"])))
    e["inv_valor_costo"] = float(sum(int(r["existencia"]) * Decimal(cat[r["sku"]]["costo_mxn"]) for r in inv))
    lact = [r for r in inv if cat[r["sku"]]["categoria"] == "Lácteos" and r["fecha_caducidad_lote_proximo"]]
    e["inv_lacteos_caducan_3d"] = float(sum(1 for r in lact if r["fecha_caducidad_lote_proximo"] <= "2026-09-04"))
    corte = date(2026, 9, 1)
    e["inv_lacteos_retiro_hoy"] = float(sum(
        1 for r in lact if date.fromisoformat(r["fecha_caducidad_lote_proximo"]) - timedelta(days=2) <= corte))

    e["tickets_pendientes"] = float(sum(1 for r in tk if r["estado"] in ("Abierto", "En proceso")))
    e["tickets_criticos"] = float(sum(1 for r in tk if r["prioridad"] == "Crítica"))
    e["tickets_alta_critica_pendientes"] = float(sum(
        1 for r in tk if r["prioridad"] in ("Alta", "Crítica") and r["estado"] in ("Abierto", "En proceso")))
    por_tienda = defaultdict(int)
    for r in tk:
        por_tienda[r["tienda_id"]] += 1
    e["tickets_tienda_top"] = float(max(por_tienda.values()))
    return e


if __name__ == "__main__":
    for k, v in calcular().items():
        print(f"{k:<36} {v:,.2f}")
