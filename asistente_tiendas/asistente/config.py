"""Configuración central: rutas, periodo cubierto por los datos y modelo."""
from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_DATOS = RAIZ / "datos"
DIR_POLITICAS = RAIZ / "politicas"
MANIFEST = RAIZ / "datos_manifest.json"
INDICE_POLITICAS = RAIZ / "politicas_index.json"

# Cobertura de los datos (según datos/diccionario_datos.md).
VENTAS_DESDE = "2026-06-01"
VENTAS_HASTA = "2026-08-31"
FECHA_CORTE = "2026-09-01"  # corte de inventario y estado de tickets

# Modelo. Se puede cambiar con la variable de entorno GEMINI_MODEL.
MODELO_DEFAULT = "gemini-3.5-flash-lite"
NIVEL_RAZONAMIENTO_DEFAULT = "low"  # GEMINI_THINKING: minimal | low | medium | high | off

# Precio de lista del nivel PAGADO (USD por 1M de tokens), consultado el 2026-12-08 en
# https://ai.google.dev/gemini-api/docs/pricing. En el plan gratuito el costo real es $0;
# estos precios sirven para estimar cuánto costaría en producción.
# El razonamiento ("thinking") se cobra como salida.
PRECIOS_USD_POR_MILLON = {
    "gemini-3.5-flash-lite": {"entrada": 0.30, "salida": 2.50},
    "gemini-3.6-flash": {"entrada": 0.75, "salida": 3.75},
    "gemini-3.8-flash": {"entrada": 0.75, "salida": 3.75},
}
FECHA_CONSULTA_PRECIOS = "2026-12-08"

MAX_RONDAS_HERRAMIENTAS = 4


def modelo() -> str:
    return os.getenv("GEMINI_MODEL", "").strip() or MODELO_DEFAULT


def nivel_razonamiento() -> str:
    return (os.getenv("GEMINI_THINKING", "").strip() or NIVEL_RAZONAMIENTO_DEFAULT).lower()


def llave_api() -> str | None:
    llave = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    return llave or None
