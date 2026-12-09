"""Pruebas del agente con un modelo simulado (no requieren llave ni internet)."""
import json

import pytest
from google.genai import types

from asistente.agente import Agente, ClienteGemini, ErrorProveedor, RespuestaModelo, declaraciones, instrucciones


def llamada(nombre, **args):
    contenido = types.Content(role="model", parts=[types.Part.from_function_call(name=nombre, args=args)])
    return RespuestaModelo([(nombre, args)], "", contenido, entrada=100, salida=20)


def texto(t):
    return RespuestaModelo([], t, types.Content(role="model", parts=[types.Part.from_text(text=t)]), entrada=120, salida=15)


class ModeloSimulado:
    def __init__(self, guion):
        self.guion = list(guion)

    def generar(self, contenidos, sistema, funciones):
        siguiente = self.guion.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


def agente(datos, indice, *guion):
    return Agente(datos, indice, cliente=ModeloSimulado(guion), modelo="gemini-3.5-flash-lite")


def _enviado(a: Agente) -> str:
    partes = []
    for envio in a.contenidos_enviados:
        for c in envio:
            partes.append(c.model_dump_json() if hasattr(c, "model_dump_json") else str(c))
    return "\n".join(partes) + a.sistema + json.dumps(a.funciones, ensure_ascii=False)


def _valores(resultado):
    """Representaciones textuales de las cifras de un resultado (para buscarlas en lo enviado)."""
    vals = set()
    numeros = list(resultado.totales.values())
    if resultado.tabla is not None:
        for c in resultado.tabla.select_dtypes("number").columns:
            numeros += resultado.tabla[c].dropna().tolist()
    for x in numeros:
        if x is None or abs(x) < 1000:
            continue  # números pequeños (p. ej. 12) aparecen legítimamente en el esquema
        vals |= {f"{x:.2f}", f"{x:,.2f}", str(x), f"{x:.1f}"}
    return vals


def test_pregunta_de_datos_no_filtra_valores_al_modelo(datos, indice):
    a = agente(datos, indice,
               llamada("consultar_ventas", agrupar_por=["tienda", "mes"]),
               texto("Aquí tienes la venta neta por tienda y mes."))
    r = a.responder("¿Cuánto vendió cada tienda por mes?")
    assert r.error is None and r.texto == "Aquí tienes la venta neta por tienda y mes."
    assert r.bloques and "Venta neta" in r.bloques[0].markdown
    enviado = _enviado(a)
    fugas = [v for v in _valores(r.resultados[0]) if v in enviado]
    assert not fugas, f"valores enviados al modelo: {fugas[:5]}"
    assert r.uso.entrada == 220 and r.uso.llamadas_api == 2
    assert r.costo_usd is not None and r.costo_usd > 0


def test_cifras_escritas_por_el_modelo_se_descartan(datos, indice):
    a = agente(datos, indice,
               llamada("consultar_ventas", tiendas=["T02"]),
               texto("Cumbres vendió 1,234,567 pesos."))
    r = a.responder("¿Cuánto vendió Cumbres?")
    assert r.texto == ""
    assert r.eventos_guardrail
    assert "Venta neta" in r.bloques[0].markdown


def test_politica_verificada(datos, indice):
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
               texto("La tolerancia mensual de Lácteos es 1.8 % de la venta y el umbral de alerta 2.8 % [POL-OPS-014 §4]."))
    r = a.responder("¿Cuánta merma se tolera en lácteos?")
    assert "1.8" in r.texto and not r.eventos_guardrail


def test_politica_con_numero_inventado_cae_a_texto_original(datos, indice):
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
               texto("La tolerancia de Lácteos es 4 % [POL-OPS-014 §4]."),
               texto("Es 9.9 % [POL-OPS-014 §4]."))
    r = a.responder("¿Cuánta merma se tolera en lácteos?")
    assert "texto original" in r.texto and "Lácteos 1.8 2.8" in r.texto
    assert len(r.eventos_guardrail) == 2


def test_limitacion_conocida_numero_existente_mal_atribuido(datos, indice):
    """Límite documentado: el verificador comprueba que el número exista en la sección, no a qué
    renglón pertenece. 4.5 es la tolerancia de Frutas y verduras, no de Lácteos, y pasa.
    Mitigación: la interfaz muestra el texto original de la sección junto a la respuesta."""
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
               texto("La tolerancia de Lácteos es 4.5 % [POL-OPS-014 §4]."))
    r = a.responder("¿Cuánta merma se tolera en lácteos?")
    assert "4.5" in r.texto
    assert r.bloques[0].secciones  # el texto original queda disponible para la usuaria


def test_politica_corregida_en_segundo_intento(datos, indice):
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
               texto("La tolerancia de Lácteos es 4 % [POL-OPS-014 §4]."),
               texto("La tolerancia de Lácteos es 1.8 % [POL-OPS-014 §4]."))
    r = a.responder("¿Cuánta merma se tolera en lácteos?")
    assert r.texto.startswith("La tolerancia de Lácteos es 1.8")


def test_busqueda_de_una_palabra_reintenta_con_la_pregunta(datos, indice):
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="abrir"),
               texto("El gerente llega a las 5:30 horas [FAQ-OPS-001 P1]."))
    r = a.responder("¿A qué hora tiene que llegar el gerente para abrir la tienda?")
    assert r.resultados[0].estado == "ok"
    assert "5:30" in r.texto and not r.intentos_rechazados


def test_cita_en_otro_formato_se_acepta_y_normaliza(datos, indice):
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="tolerancia de merma en lacteos"),
               texto("La tolerancia mensual de Lácteos es 1.8 % (POL-OPS-014, sección 4)."))
    r = a.responder("¿Cuánta merma se tolera en lácteos?")
    assert r.texto.endswith("[POL-OPS-014 §4].") and not r.eventos_guardrail


def test_abstencion(datos, indice):
    a = agente(datos, indice,
               llamada("declarar_sin_informacion", tema="merma de T03", motivo="no_existe_en_datos"),
               texto("No tengo ese dato."))
    r = a.responder("¿Cuál fue la merma de la tienda Anáhuac en julio?")
    assert r.abstencion
    assert "No tengo ese dato" in r.bloques[0].markdown


def test_fuera_de_periodo_es_abstencion(datos, indice):
    a = agente(datos, indice,
               llamada("consultar_ventas", fecha_inicio="2026-09-01", fecha_fin="2026-09-30"),
               texto("No hay datos para ese periodo."))
    r = a.responder("¿Cuánto vendí en septiembre?")
    assert r.abstencion and "2026-08-31" in r.bloques[0].markdown


def test_parametro_corregido_oculta_intento_fallido(datos, indice):
    a = agente(datos, indice,
               llamada("consultar_ventas", categoria="Leche"),
               llamada("consultar_ventas", subcategoria="Leche"),
               texto("Estas son las ventas de leche."))
    r = a.responder("¿Cuánta leche vendí?")
    assert len(r.resultados) == 2 and len(r.bloques) == 1


def test_error_del_proveedor_no_rompe(datos, indice):
    a = agente(datos, indice, ErrorProveedor("Se alcanzó el límite del plan gratuito"))
    r = a.responder("hola")
    assert r.error and not r.bloques


def test_historial_sin_valores(datos, indice):
    a = agente(datos, indice,
               llamada("consultar_ventas", tiendas=["T01"]), texto("Aquí está."),
               llamada("consultar_ventas", tiendas=["T01"], fecha_inicio="2026-08-01", fecha_fin="2026-08-31"),
               texto("Y aquí agosto."))
    r1 = a.responder("¿Cuánto vendió Valle Norte?")
    a.responder("¿Y solo en agosto?")
    enviado = _enviado(a)
    assert not [v for v in _valores(r1.resultados[0]) if v in enviado]


def test_configuracion_gemini_se_construye_sin_red(datos):
    c = ClienteGemini("llave-de-prueba", "gemini-3.5-flash-lite", "low")
    cfg = c._config(instrucciones(datos), declaraciones(datos))
    nombres = [f.name for f in cfg.tools[0].function_declarations]
    assert "consultar_ventas" in nombres and "buscar_politicas" in nombres
    assert cfg.temperature == 0


def test_pregunta_de_capacidades_la_responde_el_codigo(datos, indice):
    a = agente(datos, indice, llamada("describir_capacidades"), texto("Esto es lo que puedo consultar."))
    r = a.responder("¿De qué información dispones?")
    assert r.error is None and not r.abstencion
    contenido = "\n".join(b.markdown for b in r.bloques)
    assert "2026-06-01" in contenido and "POL-OPS-014" in contenido


def test_texto_sin_consultas_rechazado_muestra_capacidades(datos, indice):
    # El modelo describe sus datos por su cuenta con fechas; el verificador lo rechaza
    # y, en lugar de quedar vacío, se muestra la descripción que escribe el código.
    a = agente(datos, indice, texto("Tengo inventario al corte del 1 de septiembre y ventas de 3 meses."))
    r = a.responder("¿Qué datos tienes?")
    assert r.texto == ""
    assert [ll["funcion"] for ll in r.llamadas] == ["describir_capacidades"]
    assert "No tengo:" in r.bloques[0].markdown


def test_busqueda_se_complementa_con_la_pregunta_original(datos, indice):
    # El modelo busca sin la palabra "lácteos"; la pregunta original sí la trae.
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="cuándo se deben retirar los productos que van a caducar",
                       documento="POL-OPS-014"),
               texto("Los lácteos se retiran dos días antes de caducar [POL-OPS-014 §5.2]."))
    r = a.responder("¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos?")
    citas = [s.cita for s, _ in r.resultados[0].secciones]
    assert "[POL-OPS-014 §5.2]" in citas and len(citas) <= 6
    assert "[POL-OPS-014 §5.2]" in r.texto


def test_sin_informacion_no_se_mezcla_con_texto_del_modelo(datos, indice):
    # Caso real: el modelo buscó en políticas, no encontró nada y aun así escribió que sí tenía información.
    a = agente(datos, indice,
               llamada("buscar_politicas", consulta="vacaciones del personal"),
               texto("Tengo información sobre las políticas internas de la empresa."))
    r = a.responder("¿Qué dice la política de vacaciones del personal?")
    assert r.abstencion
    assert r.texto == ""
    assert "No tengo ese dato" in r.bloques[0].markdown
    assert "Tengo información" not in " ".join(b.markdown for b in r.bloques)
