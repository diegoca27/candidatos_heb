import csv
import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from asistente.datos import cargar_datos  # noqa: E402
from asistente.politicas import IndicePoliticas  # noqa: E402


@pytest.fixture(scope="session")
def datos():
    return cargar_datos()


@pytest.fixture(scope="session")
def indice():
    return IndicePoliticas.cargar()


def leer_csv(nombre):
    """Lectura independiente (librería estándar) para comparar contra pandas."""
    with open(RAIZ / "datos" / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="session")
def ventas_csv():
    return leer_csv("ventas.csv")


@pytest.fixture(scope="session")
def catalogo_csv():
    return {r["sku"]: r for r in leer_csv("catalogo_productos.csv")}


def suma(filas, campo="venta_neta_mxn"):
    return float(sum(Decimal(f[campo]) for f in filas))
