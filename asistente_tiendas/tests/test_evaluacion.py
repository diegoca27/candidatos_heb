"""Cruza los valores esperados (librería estándar) contra las herramientas, y prueba el evaluador."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evaluacion"))

from asistente.agente import Agente  # noqa: E402
from asistente.herramientas import ejecutar  # noqa: E402
from correr_eval import evaluar  # noqa: E402
from esperados import calcular  # noqa: E402
from test_agente import ModeloSimulado, llamada, texto  # noqa: E402

ESP = calcular()


@pytest.mark.parametrize("clave,herramienta,args,campo", [
    ("venta_total", "consultar_ventas", {}, "venta_neta_mxn"),
    ("venta_T02_2026-07", "consultar_ventas", {"tiendas": ["T02"], "fecha_inicio": "2026-07-01", "fecha_fin": "2026-07-31"}, "venta_neta_mxn"),
    ("venta_ecommerce", "consultar_ventas", {"canal": "Ecommerce"}, "venta_neta_mxn"),
    ("devoluciones_mxn", "consultar_ventas", {}, "devoluciones_mxn"),
    ("venta_T01_semana_2026-08-24", "consultar_ventas", {"tiendas": ["T01"], "fecha_inicio": "2026-08-24", "fecha_fin": "2026-08-30"}, "venta_neta_mxn"),
    ("venta_lacteos_T04", "consultar_ventas", {"tiendas": ["T04"], "categoria": "Lácteos"}, "venta_neta_mxn"),
    ("venta_leche_entera", "consultar_ventas", {"producto": "leche entera"}, "venta_neta_mxn"),
    ("venta_leche_entera_2026-07", "consultar_ventas", {"producto": "leche entera", "fecha_inicio": "2026-07-01", "fecha_fin": "2026-07-31"}, "venta_neta_mxn"),
    ("venta_subcat_leche", "consultar_ventas", {"subcategoria": "Leche"}, "venta_neta_mxn"),
    ("unidades_yogur_fresa_T03_junio", "consultar_ventas", {"tiendas": ["T03"], "producto": "yogur de fresa", "fecha_inicio": "2026-06-01", "fecha_fin": "2026-06-30"}, "unidades_netas"),
    ("inv_bajo_reorden", "consultar_inventario", {"filtro": "bajo_punto_reorden"}, "productos"),
    ("inv_valor_costo", "consultar_inventario", {}, "valor_costo_mxn"),
    ("inv_lacteos_caducan_3d", "consultar_inventario", {"filtro": "caduca_pronto", "dias_caducidad": 3, "categoria": "Lácteos"}, "productos"),
    ("tickets_pendientes", "consultar_tickets", {"estado": ["pendientes"]}, "tickets"),
    ("tickets_criticos", "consultar_tickets", {"prioridad": ["Crítica"]}, "tickets"),
    ("tickets_alta_critica_pendientes", "consultar_tickets", {"prioridad": ["Alta", "Crítica"], "estado": ["pendientes"]}, "tickets"),
])
def test_esperados_coinciden_con_herramientas(datos, indice, clave, herramienta, args, campo):
    r = ejecutar(herramienta, args, datos, indice)
    assert r.totales[campo] == pytest.approx(ESP[clave], abs=0.01)


RAIZ = Path(__file__).resolve().parent.parent


def _preguntas():
    return json.loads((RAIZ / "evaluacion" / "preguntas.json").read_text(encoding="utf-8"))


def _q(id_):
    return next(q for q in _preguntas() if q["id"] == id_)


def _ejemplos_de_la_app() -> list[str]:
    # Los mismos que muestran los botones y que el asistente sugiere en el chat.
    from asistente.ejemplos import EJEMPLOS
    return EJEMPLOS


def test_cada_ejemplo_de_la_app_esta_evaluado_y_tiene_respuesta():
    """Los botones de ejemplo solo pueden ser preguntas que el set de evaluación comprueba
    y cuya respuesta correcta NO es "no tengo ese dato"."""
    por_texto = {q["pregunta"]: q for q in _preguntas()}
    ejemplos = _ejemplos_de_la_app()
    assert len(ejemplos) == len(set(ejemplos))
    sin_evaluar = [e for e in ejemplos if e not in por_texto]
    assert not sin_evaluar, f"Ejemplos que no están en evaluacion/preguntas.json: {sin_evaluar}"
    sin_respuesta = [e for e in ejemplos
                     if por_texto[e]["tipo"] == "abstencion" or por_texto[e].get("abstencion")]
    assert not sin_respuesta, f"Ejemplos cuya respuesta correcta es abstenerse: {sin_respuesta}"


def test_evaluador_cifra_correcta(datos, indice):
    a = Agente(datos, indice, ModeloSimulado([
        llamada("consultar_ventas", tiendas=["T02"], fecha_inicio="2026-07-01", fecha_fin="2026-07-31"), texto("Listo.")]))
    ev = evaluar(_q("c02"), a.responder("x"), ESP)
    assert ev["correcta"] and ev["enrutamiento_ok"]


def test_evaluador_cifra_incorrecta(datos, indice):
    a = Agente(datos, indice, ModeloSimulado([
        llamada("consultar_ventas", tiendas=["T02"], fecha_inicio="2026-06-01", fecha_fin="2026-06-30"), texto("Listo.")]))
    ev = evaluar(_q("c02"), a.responder("x"), ESP)
    assert not ev["correcta"] and "valores_faltantes" in ev


def test_evaluador_abstencion(datos, indice):
    a = Agente(datos, indice, ModeloSimulado([llamada("declarar_sin_informacion", motivo="no_existe_en_datos"), texto("")]))
    assert evaluar(_q("a01"), a.responder("x"), ESP)["correcta"]
    b = Agente(datos, indice, ModeloSimulado([llamada("consultar_ventas", tiendas=["T03"]), texto("")]))
    assert not evaluar(_q("a01"), b.responder("x"), ESP)["correcta"]


def test_evaluador_politica(datos, indice):
    a = Agente(datos, indice, ModeloSimulado([
        llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
        texto("Lácteos: tolerancia mensual 1.8 % y umbral de alerta 2.8 % [POL-OPS-014 §4].")]))
    assert evaluar(_q("p01"), a.responder("x"), ESP)["correcta"]
