import pytest

from asistente.verificacion import citas_en, normalizar_citas, verificar


def _sec(indice, doc, sec):
    return [(next(s for s in indice.secciones if s.documento == doc and s.seccion == sec), 1.0)]


def test_texto_de_datos_sin_cifras_pasa():
    assert verificar("Aquí tienes la venta neta por tienda.", [], hubo_datos=True).ok


def test_texto_de_datos_con_cifras_se_rechaza():
    v = verificar("La venta fue de $1,810,013.", [], hubo_datos=True)
    assert not v.ok and v.numeros_sin_respaldo == [1810013.0]


def test_politica_con_cita_y_numeros_del_texto(indice):
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("La tolerancia mensual de Lácteos es 1.8 % y el umbral de alerta 2.8 % [POL-OPS-014 §4].",
                  secs, hubo_datos=False)
    assert v.ok, v.problemas


def test_politica_numero_inventado(indice):
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("La tolerancia de Lácteos es 3.1 % [POL-OPS-014 §4].", secs, hubo_datos=False)
    assert not v.ok and 3.1 in v.numeros_sin_respaldo


def test_politica_cita_no_recuperada(indice):
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("Se retiran dos días antes [POL-OPS-014 §5.2].", secs, hubo_datos=False)
    assert not v.ok and v.citas_invalidas


def test_politica_sin_cita(indice):
    secs = _sec(indice, "POL-OPS-014", "4")
    assert not verificar("La tolerancia de lácteos es baja.", secs, hubo_datos=False).ok


def test_numeros_en_palabras(indice):
    # El texto dice "cinco días hábiles"; el modelo puede escribir 5.
    secs = _sec(indice, "POL-OPS-014", "4.1")
    assert verificar("Tienes 5 días hábiles para enviar el plan [POL-OPS-014 §4.1].", secs, hubo_datos=False).ok


@pytest.mark.parametrize("variante", [
    "[POL-OPS-014 §4]", "(POL-OPS-014 §4)", "[POL-OPS-014, §4]", "(POL-OPS-014, sección 4)",
    "POL-OPS-014 §4", "POL-OPS-014, sección 4", "[POL-OPS-014 sección 4]",
])
def test_formatos_de_cita_se_normalizan(variante):
    assert citas_en(normalizar_citas(f"La tolerancia es 1.8 % {variante}.")) == [("POL-OPS-014", "4")]


def test_formatos_de_cita_faq():
    for v in ("[FAQ-OPS-001 P17]", "(FAQ-OPS-001, P17)", "FAQ-OPS-001 P17", "[FAQ-OPS-001, pregunta P17]"):
        assert citas_en(normalizar_citas(f"Hasta 3,000 {v}.")) == [("FAQ-OPS-001", "P17")], v


def test_codigos_y_referencias_no_cuentan_como_cifras(indice):
    # Los dígitos de "014", "§4" y "P17" son referencias, no cifras inventadas.
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("Según la tabla de la sección 4 (POL-OPS-014, sección 4), Lácteos tolera 1.8 %.", secs, hubo_datos=False)
    assert v.ok, v.problemas


def test_cifra_inventada_sigue_detectandose_con_cita_suelta(indice):
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("Lácteos tolera 7.7 % (POL-OPS-014, sección 4).", secs, hubo_datos=False)
    assert not v.ok and v.numeros_sin_respaldo == [7.7]


def test_ids_de_tienda_no_son_cifras(indice):
    # Caso real de la evaluación: "(T04)" se leía como la cifra 4.
    secs = _sec(indice, "POL-OPS-014", "4")
    v = verificar("Frutas y verduras: 4.5 % [POL-OPS-014 §4]. Lomas del Sur (T04) es formato Mi Tienda.",
                  secs, hubo_datos=False)
    assert v.ok, v.problemas
    assert verificar("Las tiendas Mi Tienda son T03 y T04.", [], hubo_datos=True).ok


def test_cita_multiple_se_expande():
    assert citas_en(normalizar_citas("30 días [PRO-SAC-021 §3, §2].")) == [("PRO-SAC-021", "3"), ("PRO-SAC-021", "2")]


def test_anio_de_cobertura_permitido_en_datos():
    assert verificar("Solo hay datos de junio a agosto de 2026.", [], hubo_datos=True).ok
    assert not verificar("Vendiste 2027 piezas.", [], hubo_datos=True).ok


def test_numero_de_la_pregunta_solo_sin_datos(indice):
    secs = _sec(indice, "PRO-SAC-021", "9")
    texto = "Una devolución de 15,000 pesos la autoriza el Gerente de Tienda [PRO-SAC-021 §9]."
    assert verificar(texto, secs, hubo_datos=False, pregunta="¿quién autoriza 15,000 pesos?").ok
    assert not verificar(texto, secs, hubo_datos=True, pregunta="¿quién autoriza 15,000 pesos?").ok


@pytest.mark.parametrize("entrada", [
    "15 días [FAQ-OPS-001 P15, PRO-SAC-021 §3.2].",
    "15 días [FAQ-OPS-001 P15; PRO-SAC-021 sección 3.2].",
    "15 días [FAQ-OPS-001 P15 y PRO-SAC-021 §3.2].",
])
def test_cita_con_varios_documentos_se_separa(entrada):
    salida = normalizar_citas(entrada)
    assert "[[" not in salida and "]]" not in salida
    assert citas_en(salida) == [("FAQ-OPS-001", "P15"), ("PRO-SAC-021", "3.2")]


def test_parentesis_con_prosa_no_se_toca():
    entrada = "(según la FAQ-OPS-001 P15 y el PRO-SAC-021 §3.2)"
    assert "según la" in normalizar_citas(entrada)
