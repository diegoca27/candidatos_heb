import shutil

import pytest

from asistente import config
from asistente.datos import ErrorIntegridad, cargar_datos
from conftest import leer_csv, suma


def test_carga_completa_sin_perder_filas(datos):
    assert len(datos.tiendas) == 4
    assert len(datos.catalogo) == 121
    assert len(datos.ventas) == 41859
    assert len(datos.inventario) == 480
    assert len(datos.tickets) == 285
    assert datos.advertencias == []


def test_total_coincide_con_lectura_independiente(datos, ventas_csv):
    assert round(datos.ventas["venta_neta_mxn"].sum(), 2) == round(suma(ventas_csv), 2)
    assert int(datos.ventas["unidades"].sum()) == sum(int(f["unidades"]) for f in ventas_csv)


def test_devoluciones_se_conservan(datos, ventas_csv):
    negativas = [f for f in ventas_csv if int(f["unidades"]) < 0]
    assert len(negativas) == 414
    assert int((datos.ventas["unidades"] < 0).sum()) == 414


def _copia(tmp_path):
    destino = tmp_path / "datos"
    shutil.copytree(config.DIR_DATOS, destino)
    return destino


def test_detecta_archivo_modificado(tmp_path):
    d = _copia(tmp_path)
    ruta = d / "ventas.csv"
    contenido = ruta.read_bytes().replace(b"2026-06-01,T01,SKU-1001,52,1430.00", b"2026-06-01,T01,SKU-1001,52,1431.00", 1)
    ruta.write_bytes(contenido)
    with pytest.raises(ErrorIntegridad, match="SHA-256"):
        cargar_datos(d, config.MANIFEST)


def test_detecta_fila_faltante(tmp_path):
    d = _copia(tmp_path)
    ruta = d / "inventario.csv"
    lineas = ruta.read_text(encoding="utf-8").splitlines(keepends=True)
    ruta.write_text("".join(lineas[:-1]), encoding="utf-8")
    with pytest.raises(ErrorIntegridad, match="filas"):
        cargar_datos(d, manifest=None)


def test_detecta_valor_no_numerico(tmp_path):
    d = _copia(tmp_path)
    ruta = d / "inventario.csv"
    texto = ruta.read_text(encoding="utf-8").replace("T01,SKU-1002,450,", "T01,SKU-1002,abc,", 1)
    ruta.write_text(texto, encoding="utf-8")
    with pytest.raises(ErrorIntegridad, match="no numéricos"):
        cargar_datos(d, manifest=None)


def test_detecta_fila_duplicada(tmp_path):
    d = _copia(tmp_path)
    ruta = d / "tickets_mesa_servicio.csv"
    filas = leer_csv("tickets_mesa_servicio.csv")
    lineas = ruta.read_text(encoding="utf-8").splitlines(keepends=True)
    # Reemplaza el último ticket por una copia del primero: mismo número de filas, llave repetida.
    assert filas[0]["ticket_id"] in lineas[1]
    lineas[-1] = lineas[1]
    ruta.write_text("".join(lineas), encoding="utf-8")
    with pytest.raises(ErrorIntegridad, match="llave repetida"):
        cargar_datos(d, manifest=None)


def test_detecta_tienda_inexistente(tmp_path):
    d = _copia(tmp_path)
    ruta = d / "ventas.csv"
    texto = ruta.read_text(encoding="utf-8").replace("2026-06-01,T01,SKU-1001,", "2026-06-01,T09,SKU-1001,", 1)
    ruta.write_text(texto, encoding="utf-8")
    with pytest.raises(ErrorIntegridad, match="tienda_id"):
        cargar_datos(d, manifest=None)
