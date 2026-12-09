"""Extrae las secciones de los PDFs de politicas/ y escribe politicas_index.json.

Uso:  python scripts/construir_indice_politicas.py
Solo hace falta correrlo si cambian los PDFs (el índice ya viene en el repositorio).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from asistente import config  # noqa: E402
from asistente.politicas import construir_indice  # noqa: E402

indice = construir_indice()
config.INDICE_POLITICAS.write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
for d in indice["documentos"]:
    print(f"{d['codigo']:<12} v{d['version']:<4} {d['num_secciones']:>3} secciones  {d['archivo']}")
print(f"Total: {len(indice['secciones'])} secciones -> {config.INDICE_POLITICAS.name}")
