import json
import re

import pytest

from asistente.herramientas import ejecutar
from conftest import leer_csv, suma


def run(datos, indice, nombre, **args):
    return ejecutar(nombre, args, datos, indice)


# ---------------------------------------------------------------- reconciliación

@pytest.mark.parametrize("dim", ["tienda", "mes", "semana", "dia", "dia_semana", "categoria",
                                 "subcategoria", "producto", "canal"])
def test_toda_agrupacion_suma_el_total(datos, indice, ventas_csv, dim):
    r = run(datos, indice, "consultar_ventas", agrupar_por=[dim])
    assert r.estado == "ok"
    total = suma(ventas_csv)
    assert r.tabla["venta_neta_mxn"].sum() == pytest.approx(total, abs=0.05)
    assert r.totales["venta_neta_mxn"] == pytest.approx(total, abs=0.01)


def test_venta_tienda_mes(datos, indice, ventas_csv):
    r = run(datos, indice, "consultar_ventas", tiendas=["T02"], fecha_inicio="2026-07-01", fecha_fin="2026-07-31")
    esperado = suma([f for f in ventas_csv if f["tienda_id"] == "T02" and f["fecha"].startswith("2026-07")])
    assert r.totales["venta_neta_mxn"] == pytest.approx(esperado, abs=0.01)


def test_tienda_por_nombre(datos, indice):
    a = run(datos, indice, "consultar_ventas", tiendas=["Cumbres"])
    b = run(datos, indice, "consultar_ventas", tiendas=["T02"])
    assert a.totales == b.totales


def test_devoluciones(datos, indice, ventas_csv):
    r = run(datos, indice, "consultar_ventas")
    esperado = -suma([f for f in ventas_csv if int(f["unidades"]) < 0])
    assert r.totales["devoluciones_mxn"] == pytest.approx(esperado, abs=0.01)


def test_ecommerce(datos, indice, ventas_csv):
    r = run(datos, indice, "consultar_ventas", canal="Ecommerce")
    assert r.totales["venta_neta_mxn"] == pytest.approx(suma([f for f in ventas_csv if f["canal"] == "Ecommerce"]), abs=0.01)
    assert "ecommerce_solo_supermercado" in [c for c, _ in r.advertencias]


# ---------------------------------------------------------------- trampas de los datos

def test_leche_entera_une_sku_sustituto(datos, indice, ventas_csv):
    r = run(datos, indice, "consultar_ventas", producto="leche entera")
    esperado = suma([f for f in ventas_csv if f["sku"] in ("SKU-1001", "SKU-1121")])
    assert r.estado == "ok"
    assert r.totales["venta_neta_mxn"] == pytest.approx(esperado, abs=0.01)
    assert "producto_con_sustituto" in [c for c, _ in r.advertencias]


def test_sku_descontinuado_en_inventario_muestra_sustituto(datos, indice):
    r = run(datos, indice, "consultar_inventario", producto="SKU-1001")
    assert r.estado == "ok"
    assert set(r.tabla["producto"].str[:8]) == {"SKU-1121"}


def test_producto_generico_es_ambiguo(datos, indice):
    r = run(datos, indice, "consultar_ventas", producto="leche")
    assert r.estado == "ambiguo"
    assert len(r.opciones) == 7


def test_producto_inexistente(datos, indice):
    r = run(datos, indice, "consultar_ventas", producto="licuadora")
    assert r.estado == "sin_datos" and r.codigo == "producto_no_encontrado"


def test_ecommerce_en_mi_tienda(datos, indice):
    r = run(datos, indice, "consultar_ventas", tiendas=["T03", "T04"], canal="Ecommerce")
    assert r.estado == "sin_datos" and r.codigo == "sin_ecommerce"


def test_fuera_de_periodo(datos, indice):
    r = run(datos, indice, "consultar_ventas", fecha_inicio="2026-09-01", fecha_fin="2026-09-30")
    assert r.estado == "sin_datos" and r.codigo == "fuera_de_periodo"
    assert r.tabla is None and not r.totales


def test_periodo_recortado(datos, indice, ventas_csv):
    r = run(datos, indice, "consultar_ventas", fecha_inicio="2026-08-15", fecha_fin="2026-09-15")
    esperado = suma([f for f in ventas_csv if "2026-08-15" <= f["fecha"] <= "2026-08-31"])
    assert r.totales["venta_neta_mxn"] == pytest.approx(esperado, abs=0.01)
    assert "periodo_recortado" in [c for c, _ in r.advertencias]


def test_parametros_invalidos(datos, indice):
    assert run(datos, indice, "consultar_ventas", tiendas=["T09"]).estado == "parametro_invalido"
    assert run(datos, indice, "consultar_ventas", fecha_inicio="julio").estado == "parametro_invalido"
    assert run(datos, indice, "consultar_ventas", categoria="Electrónica").estado == "parametro_invalido"
    assert run(datos, indice, "consultar_ventas", inventado=1).estado == "parametro_invalido"
    assert run(datos, indice, "no_existe").estado == "parametro_invalido"
    # Caso real de la evaluación: "top 5 productos" sin agrupar devolvía solo el total.
    r = run(datos, indice, "consultar_ventas", top_n=5, ordenar_por="venta_neta_mxn")
    assert r.estado == "parametro_invalido" and r.codigo == "requiere_agrupacion"


# ---------------------------------------------------------------- inventario y tickets

def test_bajo_punto_reorden(datos, indice):
    esperado = sum(1 for f in leer_csv("inventario.csv") if int(f["existencia"]) <= int(f["punto_reorden"]))
    r = run(datos, indice, "consultar_inventario", filtro="bajo_punto_reorden")
    assert r.totales["productos"] == esperado == 17


def test_caduca_pronto(datos, indice):
    esperado = sum(1 for f in leer_csv("inventario.csv")
                   if f["fecha_caducidad_lote_proximo"] and f["fecha_caducidad_lote_proximo"] <= "2026-09-04")
    r = run(datos, indice, "consultar_inventario", filtro="caduca_pronto", dias_caducidad=3)
    assert r.totales["productos"] == esperado


def test_valor_inventario(datos, indice, catalogo_csv):
    esperado = sum(int(f["existencia"]) * float(catalogo_csv[f["sku"]]["costo_mxn"]) for f in leer_csv("inventario.csv"))
    r = run(datos, indice, "consultar_inventario", agrupar_por="tienda")
    assert r.totales["valor_costo_mxn"] == pytest.approx(esperado, abs=0.05)


def test_tickets(datos, indice):
    tk = leer_csv("tickets_mesa_servicio.csv")
    r = run(datos, indice, "consultar_tickets", agrupar_por="tienda")
    assert r.tabla["tickets"].sum() == len(tk) == 285
    p = run(datos, indice, "consultar_tickets", estado=["pendientes"])
    assert p.totales["tickets"] == sum(1 for f in tk if f["estado"] in ("Abierto", "En proceso"))
    t3 = run(datos, indice, "consultar_tickets", tiendas=["T03"], prioridad=["Crítica", "Alta"])
    assert t3.totales["tickets"] == sum(1 for f in tk if f["tienda_id"] == "T03" and f["prioridad"] in ("Crítica", "Alta"))


# ---------------------------------------------------------------- lo que ve el LLM

CLAVES_PERMITIDAS = {"estado", "codigo", "significado", "filas_resultado", "columnas", "avisos", "num_opciones", "nota"}


@pytest.mark.parametrize("nombre,args", [
    ("consultar_ventas", {"agrupar_por": ["tienda", "mes"]}),
    ("consultar_ventas", {"producto": "leche entera"}),
    ("consultar_ventas", {"producto": "leche"}),
    ("consultar_ventas", {"fecha_inicio": "2026-09-01"}),
    ("consultar_inventario", {"filtro": "caduca_pronto"}),
    ("consultar_inventario", {"agrupar_por": "categoria"}),
    ("consultar_tickets", {"vista": "lista", "estado": ["pendientes"]}),
    ("consultar_tickets", {"agrupar_por": "titulo"}),
    ("info_tiendas", {}),
    ("consultar_catalogo", {"estatus": "Descontinuado"}),
])
def test_el_llm_no_recibe_valores(datos, indice, nombre, args):
    r = run(datos, indice, nombre, **args)
    meta = r.para_llm()
    assert set(meta) <= CLAVES_PERMITIDAS
    # Quitando textos fijos de los códigos, conteos y nombres de columnas (esquema), no queda ningún dígito.
    sin_fijos = {k: v for k, v in meta.items()
                 if k not in ("significado", "filas_resultado", "avisos", "columnas", "num_opciones")}
    if "avisos" in meta:
        sin_fijos["avisos"] = [a["codigo"] for a in meta["avisos"]]
    assert not re.search(r"\d", json.dumps(sin_fijos, ensure_ascii=False))
    # Ningún nombre de producto ni texto de ticket.
    texto = json.dumps(meta, ensure_ascii=False)
    assert "Leche" not in texto and "SKU-" not in texto and "fuga" not in texto.lower()


def test_busqueda_agrega_la_seccion_padre(datos, indice):
    # §3.2 (notas sobre electrodomésticos) no trae el plazo; está en la tabla de §3 (30 días naturales).
    r = run(datos, indice, "buscar_politicas", consulta="¿Cuánto tiempo tiene un cliente para devolver una licuadora?")
    citas = [s.cita for s, _ in r.secciones]
    assert "[PRO-SAC-021 §3.2]" in citas and "[PRO-SAC-021 §3]" in citas
    assert citas.index("[PRO-SAC-021 §3]") == citas.index("[PRO-SAC-021 §3.2]") + 1
    assert len(citas) <= 6


def test_describir_capacidades_no_envia_valores_al_modelo(datos, indice):
    r = run(datos, indice, "describir_capacidades")
    assert r.estado == "ok"
    meta = r.para_llm()
    assert not re.search(r"\d", json.dumps(meta, ensure_ascii=False))
    from asistente.redaccion import redactar
    texto = redactar(r).markdown
    assert "2026-06-01" in texto and "2026-08-31" in texto and "2026-09-01" in texto
    assert "41,859" in texto and "POL-OPS-014" in texto and "No tengo" in texto


@pytest.mark.parametrize("tema,esperado", [
    ("politicas", ["PRO-SAC-021", "versión 4.0", "Reglas de retiro de anaquel", "25 preguntas frecuentes"]),
    ("tiendas", ["T03 · Tienda Anáhuac", "Mi Tienda", "sin Ecommerce"]),
    ("catalogo", ["121 productos", "1 descontinuado", "**Lácteos** (13 productos)"]),
    ("ventas", ["2026-06-01", "venta neta", "día de la semana", "Ecommerce solo en"]),
    ("inventario", ["2026-09-01", "bajo punto de reorden", "cobertura estimada"]),
    ("tickets", ["285 tickets", "Crítica", "pendientes = Abierto o En proceso"]),
    ("preguntas", ["¿Cuánto vendió cada tienda en agosto?", "No tengo:"]),
])
def test_capacidades_por_tema(datos, indice, tema, esperado):
    from asistente.redaccion import redactar
    r = run(datos, indice, "describir_capacidades", tema=tema)
    assert r.estado == "ok"
    assert not re.search(r"\d", json.dumps(r.para_llm(), ensure_ascii=False))  # nada de esto va al modelo
    texto = redactar(r).markdown
    for e in esperado:
        assert e in texto, (tema, e)


def test_capacidades_tema_invalido(datos, indice):
    assert run(datos, indice, "describir_capacidades", tema="clima").estado == "parametro_invalido"
