"""Prueba la interfaz Streamlit sin navegador (streamlit.testing)."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from asistente.agente import Agente
from test_agente import ModeloSimulado, llamada, texto

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_sin_llave_muestra_instrucciones(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("llave gratuita de Gemini" in w.value for w in at.warning)


def test_flujo_de_chat_con_modelo_simulado(datos, indice):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["agente"] = Agente(datos, indice, cliente=ModeloSimulado([
        llamada("consultar_ventas", agrupar_por=["tienda"], fecha_inicio="2026-08-01", fecha_fin="2026-08-31"),
        texto("Aquí tienes la venta neta por tienda en agosto."),
    ]), modelo="gemini-3.5-flash-lite")
    at.session_state["error_agente"] = None
    at.run()
    at.chat_input[0].set_value("¿Cuánto vendió cada tienda en agosto?").run()
    assert not at.exception
    contenido = " ".join(m.value for m in at.markdown)
    assert "Venta neta" in contenido and "T01 · Tienda Valle Norte" in contenido
    assert len(at.dataframe) == 1
    # Tokens y costo no se muestran en producción.
    visibles = " ".join(c.value for c in at.caption) + " " + contenido
    assert "Tokens" not in visibles and "USD" not in visibles


def test_boton_de_ejemplo_hace_la_pregunta(datos, indice):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["agente"] = Agente(datos, indice, cliente=ModeloSimulado([
        llamada("consultar_ventas", agrupar_por=["tienda"], fecha_inicio="2026-08-01", fecha_fin="2026-08-31"),
        texto("Aquí tienes la venta neta por tienda en agosto."),
    ]), modelo="gemini-3.5-flash-lite")
    at.session_state["error_agente"] = None
    at.run()
    assert len(at.chat_message) == 0
    visibles_antes = [b.key for b in at.button if b.key and b.key.startswith("ej")]
    assert visibles_antes == ["ej0", "ej1", "ej2", "ej3"]
    at.button(key="ej0").click().run()  # "¿Cuánto vendió cada tienda en agosto?"
    assert not at.exception
    assert at.chat_message[0].markdown[0].value == "¿Cuánto vendió cada tienda en agosto?"
    assert len(at.dataframe) == 1
    # El ejemplo usado sale de la vista y entra el siguiente que no se ha mostrado.
    visibles_despues = [b.key for b in at.button if b.key and b.key.startswith("ej")]
    assert visibles_despues == ["ej1", "ej2", "ej3", "ej4"]
    assert any(e.label == "🔍 ¿De dónde sale esto?" for e in at.expander)


def test_sin_dato_no_muestra_de_donde_sale(datos, indice):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["agente"] = Agente(datos, indice, cliente=ModeloSimulado([
        llamada("declarar_sin_informacion", tema="merma", motivo="no_existe_en_datos"),
        texto(""),
    ]), modelo="gemini-3.5-flash-lite")
    at.session_state["error_agente"] = None
    at.run()
    at.chat_input[0].set_value("¿Cuál fue la merma de Tienda Anáhuac en julio?").run()
    assert not at.exception
    assert any("No tengo ese dato" in m.value for m in at.markdown)
    assert not any("De dónde sale" in e.label for e in at.expander)
