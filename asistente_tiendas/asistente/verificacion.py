"""Guardrail sobre el texto que escribe el modelo de lenguaje.

Reglas:
1. En turnos con consultas de datos, el texto del modelo no puede tener cifras (las cifras
   las escribe redaccion.py).
2. En respuestas de políticas, cada número debe aparecer en alguna sección recuperada
   (con dígitos o con palabras: "cinco días" = 5) y cada cita debe corresponder a una
   sección efectivamente recuperada.

Las referencias (códigos de documento como POL-OPS-014, "§4.1", "sección 5.2", "P15") no son
cifras: se reconocen y se excluyen de la verificación numérica. Las citas se normalizan al
formato [CÓDIGO §x] / [CÓDIGO Pn] antes de verificar y mostrar.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .texto import numeros_en, numeros_en_palabras

_DOC = r"([A-Z]{3}-[A-Z]{3}-\d{3})"
_SEC = r"(P\d{1,2}|\d{1,2}(?:\.\d{1,2})?)"
_MARCA = r"(?:§\s*|secci[oó]n\s+|sec\.\s*|pregunta\s+)"
# Cita entre corchetes o paréntesis: [POL-OPS-014 §4], (POL-OPS-014, sección 4), [FAQ-OPS-001, P15]
_RE_CITA_ENCERRADA = re.compile(r"[\[(]\s*" + _DOC + r"\s*[,;:]?\s*" + _MARCA + r"?" + _SEC + r"\s*[\])]")
# Cita sin corchetes, con marca explícita: POL-OPS-014 §4, FAQ-OPS-001 P15, PRO-SAC-021, sección 9
_RE_CITA_SUELTA = re.compile(_DOC + r"\s*[,;:]?\s*(?:" + _MARCA + r"(\d{1,2}(?:\.\d{1,2})?)|(P\d{1,2})\b)")
RE_CITA = re.compile(r"\[" + _DOC + r" (?:§)?" + _SEC + r"\]")
# Referencias que no son cifras.
_RE_REFERENCIAS = re.compile(r"[A-Z]{3}-[A-Z]{3}-\d{3}|" + _MARCA + r"\d{1,2}(?:\.\d{1,2})*|\bP\d{1,2}\b|"
                             r"secciones\s+\d{1,2}(?:\.\d{1,2})?(?:\s*(?:,|y)\s*\d{1,2}(?:\.\d{1,2})?)*",
                             re.IGNORECASE)

# El año de la cobertura ("junio a agosto de 2026") es parte del esquema, no un dato calculado.
_ANIOS_DE_COBERTURA = {2026.0}

_FRASES_NO_ENCONTRADO = ("no encontr", "no aparece", "no lo cubre", "no cubren", "no se menciona",
                         "no tengo", "no viene", "no dice", "no especifica", "no indica")


@dataclass
class Verificacion:
    ok: bool
    problemas: list[str] = field(default_factory=list)
    numeros_sin_respaldo: list[float] = field(default_factory=list)
    citas_invalidas: list[str] = field(default_factory=list)


def _canonica(doc: str, sec: str) -> str:
    return f"[{doc} {sec}]" if sec.startswith("P") else f"[{doc} §{sec}]"


_RE_CITA_MULTIPLE = re.compile(r"[\[(]\s*" + _DOC + r"\s*[,;:]?\s*((?:" + _MARCA + r"?" + _SEC
                               + r"\s*(?:,|;|y)\s*)+" + _MARCA + r"?" + _SEC + r")\s*[\])]")


# Contenido de corchetes o paréntesis sin anidar.
_RE_GRUPO = re.compile(r"[\[(]([^\[\]()]*)[\])]")
# Lo único que puede quedar en un grupo de citas: códigos, marcas, secciones y separadores.
_RE_PIEZAS_DE_CITA = re.compile(_DOC + r"|" + _MARCA + r"|" + _SEC + r"|[,;\s]+|\by\b", re.IGNORECASE)


def _expandir_grupo_de_documentos(m: re.Match) -> str:
    """[FAQ-OPS-001 P15, PRO-SAC-021 §3.2] -> [FAQ-OPS-001 P15] [PRO-SAC-021 §3.2].
    Solo si el grupo tiene 2+ documentos y nada más que citas (no toca paréntesis con prosa)."""
    contenido = m.group(1)
    docs = list(re.finditer(_DOC, contenido))
    if len(docs) < 2 or _RE_PIEZAS_DE_CITA.sub("", contenido).strip():
        return m.group(0)
    citas = []
    for i, d in enumerate(docs):
        fin = docs[i + 1].start() if i + 1 < len(docs) else len(contenido)
        secciones = re.findall(_SEC, re.sub(_MARCA, "", contenido[d.end():fin], flags=re.IGNORECASE))
        if not secciones:
            return m.group(0)
        citas += [_canonica(d.group(1), s) for s in secciones]
    return " ".join(citas)


def normalizar_citas(texto: str) -> str:
    """Convierte variantes de cita al formato canónico [CÓDIGO §x] / [CÓDIGO Pn]."""
    texto = _RE_GRUPO.sub(_expandir_grupo_de_documentos, texto)
    # [PRO-SAC-021 §3, §2] -> [PRO-SAC-021 §3] [PRO-SAC-021 §2]
    texto = _RE_CITA_MULTIPLE.sub(
        lambda m: " ".join(_canonica(m.group(1), s) for s in re.findall(_SEC, re.sub(_MARCA, "", m.group(2)))),
        texto)
    texto = _RE_CITA_ENCERRADA.sub(lambda m: _canonica(m.group(1), m.group(2)), texto)

    def suelta(m):
        if m.start() > 0 and m.string[m.start() - 1] == "[":
            return m.group(0)  # ya es canónica
        return _canonica(m.group(1), m.group(2) or m.group(3))
    return _RE_CITA_SUELTA.sub(suelta, texto)


def citas_en(texto: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2)) for m in RE_CITA.finditer(texto)]


def _sin_referencias(texto: str) -> str:
    return _RE_REFERENCIAS.sub(" ", RE_CITA.sub(" ", texto))


def numeros_permitidos(secciones) -> set[float]:
    # El número de sección NO se permite como cifra: así un "4 %" inventado no pasa por ser §4.
    permitidos: set[float] = set()
    for s, _ in secciones:
        bruto = _sin_referencias(f"{s.texto} {s.titulo} {s.version} {s.vigencia}")
        permitidos |= numeros_en(bruto) | numeros_en_palabras(bruto)
    return permitidos


def verificar(texto: str, secciones, *, hubo_datos: bool, pregunta: str = "") -> Verificacion:
    v = Verificacion(ok=True)
    if not texto.strip():
        return v
    texto = normalizar_citas(texto)
    recuperadas = {(s.documento, s.seccion) for s, _ in secciones}

    for doc, sec in citas_en(texto):
        if (doc, sec) not in recuperadas:
            v.citas_invalidas.append(_canonica(doc, sec))
    if v.citas_invalidas:
        v.problemas.append("Citas a secciones que no fueron recuperadas: " + ", ".join(v.citas_invalidas))

    numeros = numeros_en(_sin_referencias(texto))
    if secciones:
        permitidos = numeros_permitidos(secciones)
        if not hubo_datos:
            permitidos |= numeros_en(_sin_referencias(pregunta))  # p. ej. "una devolución de 15,000 pesos"
        v.numeros_sin_respaldo = sorted(n for n in numeros if not any(abs(n - p) < 1e-9 for p in permitidos))
        if v.numeros_sin_respaldo:
            v.problemas.append("Números que no aparecen en las secciones citadas: "
                               + ", ".join(f"{n:g}" for n in v.numeros_sin_respaldo))
        if not citas_en(texto) and not any(f in texto.lower() for f in _FRASES_NO_ENCONTRADO):
            v.problemas.append("La respuesta sobre políticas no cita documento y sección.")
    elif numeros - _ANIOS_DE_COBERTURA:
        v.numeros_sin_respaldo = sorted(numeros - _ANIOS_DE_COBERTURA)
        v.problemas.append("El texto del modelo contiene cifras; en respuestas de datos solo el sistema escribe cifras.")

    v.ok = not v.problemas
    return v
