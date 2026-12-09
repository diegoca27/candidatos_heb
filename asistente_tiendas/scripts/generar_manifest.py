"""Genera datos_manifest.json (SHA-256 y número de filas de cada archivo de datos y políticas).

Uso:  python scripts/generar_manifest.py [carpeta_original]

Si se pasa la carpeta del paquete original (la que contiene datos/ y politicas/), primero
verifica que las copias del repositorio sean idénticas byte a byte a los originales.
"""
import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def filas_csv(ruta: Path) -> int:
    import csv
    with open(ruta, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1  # sin encabezado


archivos = {}
for sub in ("datos", "politicas"):
    for ruta in sorted((RAIZ / sub).iterdir()):
        info = {"carpeta": sub, "sha256": sha256(ruta), "bytes": ruta.stat().st_size}
        if ruta.suffix == ".csv":
            info["filas"] = filas_csv(ruta)
        archivos[ruta.name] = info

if len(sys.argv) > 1:
    original = Path(sys.argv[1])
    diferencias = []
    for nombre, info in archivos.items():
        orig = original / info["carpeta"] / nombre
        if not orig.exists() or sha256(orig) != info["sha256"]:
            diferencias.append(nombre)
    if diferencias:
        sys.exit(f"ERROR: difieren del original: {diferencias}")
    print(f"OK: {len(archivos)} archivos idénticos al original en {original}")

(RAIZ / "datos_manifest.json").write_text(
    json.dumps({"archivos": archivos}, ensure_ascii=False, indent=2), encoding="utf-8")
for nombre, info in archivos.items():
    print(f"{nombre:<40} {info.get('filas', ''):>7} {info['sha256'][:16]}")
