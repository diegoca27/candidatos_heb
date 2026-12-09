"""Interfaz de chat (Streamlit).  Ejecutar:  streamlit run app.py"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")

from asistente import config  # noqa: E402
from asistente.agente import Agente, ErrorProveedor, Respuesta  # noqa: E402
from asistente.datos import ErrorIntegridad, cargar_datos  # noqa: E402
from asistente.ejemplos import EJEMPLOS  # noqa: E402
from asistente.politicas import ErrorIndicePoliticas, IndicePoliticas  # noqa: E402
from asistente.redaccion import ETIQUETAS  # noqa: E402

# Se muestran EJEMPLOS_VISIBLES a la vez; el que se usa pasa al final de la fila y entra el siguiente.
# La lista vive en asistente/ejemplos.py (la misma que el asistente sugiere en el chat).
EJEMPLOS_VISIBLES = 4

ESTILO = """<style>
/* Encabezado fijo arriba aunque la conversación crezca. 3.75rem = alto de la barra de Streamlit.
   Streamlit envuelve el contenedor en un stLayoutWrapper de su mismo alto; sticky debe ir en ese
   envoltorio (su padre sí abarca toda la página). La segunda regla es respaldo si cambia la estructura. */
[data-testid="stLayoutWrapper"]:has(> .st-key-encabezado),
.st-key-encabezado { position: sticky; top: 3.75rem; z-index: 990; background: #FFFFFF; padding-bottom: 0.5rem; }
.st-key-encabezado .titulo { background: #DC291E; color: #FFFFFF; padding: 0.9rem 1.2rem; border-radius: 0.5rem;
                             font-size: 1.6rem; font-weight: 700; }
</style>"""

st.set_page_config(page_title="Asistente de tiendas", page_icon="🛒", layout="wide")


@st.cache_resource(show_spinner="Cargando y validando datos…")
def recursos():
    return cargar_datos(), IndicePoliticas.cargar()


try:
    datos, indice = recursos()
except (ErrorIntegridad, ErrorIndicePoliticas) as e:
    st.error("**Los datos no pasaron la validación de integridad.** Para no darte cifras incorrectas, "
             "el asistente no va a responder hasta que esto se corrija.")
    st.code(str(e))
    st.stop()

if "mensajes" not in st.session_state:
    st.session_state.mensajes = []

if "agente" not in st.session_state:
    try:
        st.session_state.agente = Agente.desde_entorno(datos, indice)
        st.session_state.error_agente = None
    except ErrorProveedor as e:
        st.session_state.agente = None
        st.session_state.error_agente = str(e)

agente: Agente | None = st.session_state.agente

# ----------------------------------------------------------------------------- barra lateral
with st.sidebar:
    st.header("🛒 Asistente de tiendas")
    st.success(f"Datos validados: {datos.resumen['filas']['ventas']:,} ventas · "
               f"{datos.resumen['filas']['inventario']} registros de inventario · "
               f"{datos.resumen['filas']['tickets']} tickets · 4 políticas")
    st.caption(f"Ventas y tickets: {config.VENTAS_DESDE} a {config.VENTAS_HASTA}. "
               f"Inventario al {config.FECHA_CORTE}.")
    if datos.advertencias:
        st.warning("Advertencias de datos:\n- " + "\n- ".join(datos.advertencias))
    st.divider()
    st.caption(f"Modelo: `{agente.modelo if agente else config.modelo()}`")
    if st.button("Nueva conversación", use_container_width=True):
        st.session_state.mensajes = []
        if agente:
            agente.reiniciar()
        st.rerun()


# ----------------------------------------------------------------------------- render

def _config_columnas(df: pd.DataFrame) -> dict:
    cfg = {}
    for col in df.columns:
        etiqueta = ETIQUETAS.get(col, col)
        if col.endswith("_mxn") or (col not in ETIQUETAS and pd.api.types.is_float_dtype(df[col])):
            cfg[etiqueta] = st.column_config.NumberColumn(etiqueta, format="dollar")
        elif col.endswith("_pct"):
            cfg[etiqueta] = st.column_config.NumberColumn(etiqueta, format="%.1f")
        elif pd.api.types.is_numeric_dtype(df[col]) and col != "ticket_id":
            cfg[etiqueta] = st.column_config.NumberColumn(etiqueta, format="localized")
    return cfg


def mostrar_respuesta(resp: Respuesta):
    if resp.error:
        st.error(resp.error)
        return
    if resp.texto:
        st.markdown(resp.texto)
    secciones = []
    for b in resp.bloques:
        if b.markdown:
            st.markdown(b.markdown)
        if b.opciones:
            st.markdown("\n".join(f"- {o}" for o in b.opciones) + "\n\nEscribe el nombre completo o el SKU del que te interesa.")
        if b.tabla is not None and len(b.tabla):
            df = b.tabla.copy()
            cfg = _config_columnas(df)
            st.dataframe(df.rename(columns=ETIQUETAS), column_config=cfg, hide_index=True, use_container_width=True)
        for aviso in b.avisos:
            st.caption(f"⚠️ {aviso}")
        if b.fuente:
            st.caption(f"📄 {b.fuente}")
        secciones += b.secciones
    if not resp.texto and not resp.bloques:
        st.markdown("¿En qué te ayudo? Puedo responder sobre ventas, inventario, catálogo, tickets y políticas.")

    if secciones:
        with st.expander("📘 Texto original de las políticas consultadas"):
            for s, _ in secciones:
                st.markdown(f"**{s.titulo_documento} — {s.titulo}** {s.cita} · página(s) {', '.join(map(str, s.paginas))}")
                st.text(s.texto)
    # Sin ninguna consulta exitosa no hay fuente que mostrar (p. ej. "no tengo ese dato").
    if not any(r.estado == "ok" for r in resp.resultados):
        return
    with st.expander("🔍 ¿De dónde sale esto?"):
        st.markdown("El modelo de lenguaje solo eligió qué consultar; **no vio los datos**. "
                    "Las cifras las calculó y redactó el código a partir de los CSV.")
        if resp.llamadas:
            st.code(json.dumps(resp.llamadas, ensure_ascii=False, indent=1, default=str), language="json")
        if resp.eventos_guardrail:
            st.markdown("**Verificación:** " + " · ".join(resp.eventos_guardrail))


def _rotar_ejemplo(pregunta: str):
    """El ejemplo usado pasa al final de la fila; así entra uno que aún no se ha visto."""
    if pregunta in EJEMPLOS:
        i = EJEMPLOS.index(pregunta)
        st.session_state.fila_ejemplos.remove(i)
        st.session_state.fila_ejemplos.append(i)


def _elegir_ejemplo(ejemplo: str):
    # Callback: corre antes del siguiente rerun, así la pregunta se procesa aunque los botones
    # se dibujen al final de la página (justo arriba del cuadro de texto).
    st.session_state.pendiente = ejemplo


if "fila_ejemplos" not in st.session_state:
    st.session_state.fila_ejemplos = list(range(len(EJEMPLOS)))

# ----------------------------------------------------------------------------- chat
with st.container(key="encabezado"):
    st.markdown(ESTILO + '<div class="titulo">¿Qué está pasando en mis tiendas?</div>', unsafe_allow_html=True)

if agente is None:
    st.warning(f"**El asistente necesita una llave gratuita de Gemini.** {st.session_state.error_agente}")
    st.markdown(
        "1. Entra a https://aistudio.google.com/apikey e inicia sesión con una cuenta de Google.\n"
        "2. Crea una llave (es gratuita, no pide tarjeta).\n"
        "3. Abre el archivo `.env` de la carpeta del proyecto (si no existe, copia `.env.example` como `.env`) "
        "y pega la llave después de `GEMINI_API_KEY=`, sin comillas.\n"
        "4. Detén la app con Ctrl+C en la terminal y vuelve a correr `run.bat` (Windows) o `bash run.sh`.")
    st.stop()

for m in st.session_state.mensajes:
    with st.chat_message(m["rol"]):
        if m["rol"] == "user":
            st.markdown(m["texto"])
        else:
            mostrar_respuesta(m["respuesta"])

pregunta = st.chat_input("Pregunta sobre ventas, inventario, tickets o políticas…")
if not pregunta and st.session_state.get("pendiente"):
    pregunta = st.session_state.pop("pendiente")

if pregunta:
    _rotar_ejemplo(pregunta)  # también si la escribió a mano
    st.session_state.mensajes.append({"rol": "user", "texto": pregunta})
    with st.chat_message("user"):
        st.markdown(pregunta)
    with st.chat_message("assistant"):
        with st.spinner("Consultando…"):
            resp = agente.responder(pregunta)
        mostrar_respuesta(resp)
    st.session_state.mensajes.append({"rol": "assistant", "respuesta": resp})

# Preguntas de ejemplo: al final del flujo de la página, que queda justo arriba del cuadro de texto fijo.
st.caption("Prueba con:")
with st.container(horizontal=True, gap="small"):
    for i in st.session_state.fila_ejemplos[:EJEMPLOS_VISIBLES]:
        st.button(EJEMPLOS[i], key=f"ej{i}", on_click=_elegir_ejemplo, args=(EJEMPLOS[i],))
