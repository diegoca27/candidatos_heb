import json

import pytest

from asistente import config
from asistente.politicas import ErrorIndicePoliticas, IndicePoliticas, construir_indice


def test_indice_en_sincronia_con_los_pdfs():
    guardado = json.loads(config.INDICE_POLITICAS.read_text(encoding="utf-8"))
    assert construir_indice() == guardado


def test_secciones_completas(indice):
    faq = {s.seccion for s in indice.secciones if s.documento == "FAQ-OPS-001"}
    assert {f"P{i}" for i in range(1, 26)} <= faq
    pol = {s.seccion for s in indice.secciones if s.documento == "POL-OPS-014"}
    assert {"1.1", "4", "5.1", "5.2", "6", "13"} <= pol
    assert {d["codigo"] for d in indice.documentos} == {"FAQ-OPS-001", "MAN-OPS-007", "POL-OPS-014", "PRO-SAC-021"}


def test_tabla_de_tolerancias_extraida(indice):
    s = next(s for s in indice.secciones if s.documento == "POL-OPS-014" and s.seccion == "4")
    assert "Lácteos 1.8 2.8 Semanal" in s.texto


def test_detecta_pdf_modificado(tmp_path):
    datos = json.loads(config.INDICE_POLITICAS.read_text(encoding="utf-8"))
    datos["documentos"][0]["sha256"] = "0" * 64
    ruta = tmp_path / "indice.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ErrorIndicePoliticas):
        IndicePoliticas.cargar(ruta)


RELEVANTES = [
    ("cuantos dias tiene un cliente para devolver una licuadora", {"FAQ-OPS-001 P15", "PRO-SAC-021 3", "PRO-SAC-021 3.2"}),
    ("tolerancia de merma en lacteos", {"POL-OPS-014 4"}),
    ("a que hora debo llegar para abrir la tienda", {"FAQ-OPS-001 P1", "MAN-OPS-007 3"}),
    ("que hago si se va la luz", {"FAQ-OPS-001 P11", "MAN-OPS-007 7.2", "MAN-OPS-007 7.3"}),
    ("cuando retiro los lacteos del anaquel", {"POL-OPS-014 5.2", "FAQ-OPS-001 P10"}),
    ("devolucion sin ticket", {"PRO-SAC-021 5.1", "FAQ-OPS-001 P16", "PRO-SAC-021 8.3", "PRO-SAC-021 5.3"}),
    ("quien autoriza una devolucion de 15 mil pesos", {"PRO-SAC-021 9", "FAQ-OPS-001 P17", "PRO-SAC-021 5.3"}),
    ("como levanto un ticket a mesa de servicio prioridades", {"FAQ-OPS-001 P20", "MAN-OPS-007 9.3"}),
    ("diferencias de caja aceptables", {"FAQ-OPS-001 P3", "MAN-OPS-007 6.2"}),
    ("puedo regalar producto mermado a empleados", {"FAQ-OPS-001 P12", "POL-OPS-014 8"}),
    ("rebajas producto proximo a vencer", {"POL-OPS-014 6"}),
    ("obra remodelacion horario", {"FAQ-OPS-001 P7", "MAN-OPS-007 8.2"}),
    ("fondo fijo gasto urgente", {"FAQ-OPS-001 P4"}),
    ("temperaturas refrigeradores", {"FAQ-OPS-001 P23"}),
    ("dar telefono de un empleado", {"FAQ-OPS-001 P24"}),
    ("horario de recepcion de proveedores", {"FAQ-OPS-001 P2", "MAN-OPS-007 2"}),
    ("que hacer si se vendio un producto caducado", {"FAQ-OPS-001 P13"}),
    ("frecuencia de conteo de inventario", {"POL-OPS-014 10", "FAQ-OPS-001 P14"}),
    ("plazo devolucion perecederos", {"PRO-SAC-021 3.1", "PRO-SAC-021 3"}),
    ("reembolso tarjeta de credito", {"PRO-SAC-021 6", "PRO-SAC-021 6.1"}),
]
IRRELEVANTES = ["politica de vacaciones del personal", "precio de la gasolina", "cuanto cuesta un iphone",
                "politica de home office", "aguinaldo de los empleados", "quien gano el partido",
                "como hago un pastel", "politica de uniformes", "bonos de productividad para cajeros"]


@pytest.mark.parametrize("consulta,esperadas", RELEVANTES)
def test_busqueda_relevante(indice, consulta, esperadas):
    res = indice.buscar(consulta)
    assert res, f"sin resultados para: {consulta}"
    encontradas = {f"{s.documento} {s.seccion}" for s, _ in res}
    assert encontradas & esperadas, f"{consulta}: {encontradas}"


@pytest.mark.parametrize("consulta", IRRELEVANTES)
def test_busqueda_irrelevante_no_devuelve_nada(indice, consulta):
    assert indice.buscar(consulta) == []
