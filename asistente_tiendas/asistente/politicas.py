"""Políticas en PDF: extracción por secciones y búsqueda BM25.

La extracción se hace una vez con scripts/construir_indice_politicas.py y se guarda en
politicas_index.json (versionado). Al arrancar, la app verifica que el índice corresponda
a los PDFs actuales comparando su SHA-256.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import config
from .texto import tokens

_RE_ENCABEZADO_PAGINA = re.compile(r"^H-E-B México — Documento interno ficticio")
_RE_PIE_PAGINA = re.compile(r"· Versión [\d.]+ Página \d+\s*$")
_RE_MAYOR = re.compile(r"^(\d{1,2})\.\s+([A-ZÁÉÍÓÚÑ¿].{1,80})$")
_RE_MENOR = re.compile(r"^(\d{1,2})\.(\d{1,2})\s+([A-ZÁÉÍÓÚÑ¿].{1,80})$")
_RE_PREGUNTA = re.compile(r"^P(\d{1,2})\.\s+(.+)$")
_VINETAS = ("•", "", "▪", "")


@dataclass
class Seccion:
    documento: str          # código, p. ej. POL-OPS-014
    titulo_documento: str
    version: str
    vigencia: str
    seccion: str            # "4", "5.2" o "P15"
    titulo: str
    titulo_padre: str       # título de la sección mayor (vacío si es mayor)
    paginas: list[int] = field(default_factory=list)
    texto: str = ""

    @property
    def cita(self) -> str:
        if self.seccion.startswith("P"):
            return f"[{self.documento} {self.seccion}]"
        return f"[{self.documento} §{self.seccion}]"

    def encabezado(self) -> str:
        padre = f"{self.titulo_padre} > " if self.titulo_padre else ""
        return f"{self.titulo_documento} ({self.documento} v{self.version}) — {padre}{self.seccion} {self.titulo}"


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def _limpiar(linea: str) -> str:
    linea = linea.strip()
    for v in _VINETAS:
        if linea.startswith(v):
            return "- " + linea[len(v):].strip()
    return linea


def extraer_secciones(ruta_pdf: Path) -> list[Seccion]:
    from pypdf import PdfReader  # solo se necesita para reconstruir el índice

    lector = PdfReader(str(ruta_pdf))
    lineas: list[tuple[int, str]] = []
    for num_pagina, pagina in enumerate(lector.pages, start=1):
        for linea in (pagina.extract_text() or "").splitlines():
            if _RE_ENCABEZADO_PAGINA.search(linea) or _RE_PIE_PAGINA.search(linea):
                continue
            linea = _limpiar(linea)
            if linea:
                lineas.append((num_pagina, linea))

    texto_completo = "\n".join(l for _, l in lineas)
    meta = {
        "codigo": re.search(r"Código de documento\s+(\S+)", texto_completo).group(1),
        "version": re.search(r"^Versión\s+([\d.]+)", texto_completo, re.M).group(1),
        "vigencia": re.search(r"Fecha de vigencia\s+(.+)", texto_completo).group(1).strip(),
        "titulo": lineas[0][1],
    }

    secciones: list[Seccion] = []
    mayor, menor, pregunta = 0, 0, 0
    titulo_mayor = ""
    actual: Seccion | None = None
    i = 0

    def nueva(seccion: str, titulo: str, padre: str, pagina: int) -> Seccion:
        s = Seccion(meta["codigo"], meta["titulo"], meta["version"], meta["vigencia"],
                    seccion, titulo.strip(), padre, [pagina])
        secciones.append(s)
        return s

    while i < len(lineas):
        pagina, linea = lineas[i]
        m_mayor = _RE_MAYOR.match(linea)
        m_menor = _RE_MENOR.match(linea)
        m_preg = _RE_PREGUNTA.match(linea)
        if m_mayor and int(m_mayor.group(1)) == mayor + 1:
            mayor, menor = int(m_mayor.group(1)), 0
            titulo_mayor = m_mayor.group(2).strip()
            actual = nueva(str(mayor), titulo_mayor, "", pagina)
        elif m_menor and actual and int(m_menor.group(1)) == mayor and int(m_menor.group(2)) == menor + 1:
            menor = int(m_menor.group(2))
            actual = nueva(f"{mayor}.{menor}", m_menor.group(3), titulo_mayor, pagina)
        elif m_preg and actual and int(m_preg.group(1)) == pregunta + 1:
            pregunta = int(m_preg.group(1))
            titulo = m_preg.group(2)
            # Las preguntas largas ocupan dos líneas: se unen hasta el signo de cierre.
            while not titulo.rstrip().endswith("?") and i + 1 < len(lineas):
                i += 1
                titulo += " " + lineas[i][1]
            actual = nueva(f"P{pregunta}", titulo, titulo_mayor, pagina)
        elif actual is not None:
            if pagina not in actual.paginas:
                actual.paginas.append(pagina)
            actual.texto += ("\n" if actual.texto else "") + linea
        i += 1

    # Las secciones mayores sin texto propio (p. ej. "5. Reglas..." seguida de 5.1) no se indexan.
    return [s for s in secciones if s.texto.strip()]


def construir_indice(dir_politicas: Path = config.DIR_POLITICAS) -> dict:
    documentos = []
    secciones = []
    for pdf in sorted(dir_politicas.glob("*.pdf")):
        secs = extraer_secciones(pdf)
        documentos.append({
            "archivo": pdf.name, "sha256": sha256(pdf), "codigo": secs[0].documento,
            "titulo": secs[0].titulo_documento, "version": secs[0].version,
            "vigencia": secs[0].vigencia, "num_secciones": len(secs),
        })
        secciones.extend(asdict(s) for s in secs)
    return {"documentos": documentos, "secciones": secciones}


class ErrorIndicePoliticas(Exception):
    pass


class IndicePoliticas:
    """Búsqueda BM25 sobre secciones (sin dependencias externas)."""

    K1 = 1.5
    B = 0.75

    def __init__(self, secciones: list[Seccion], documentos: list[dict]):
        self.secciones = secciones
        self.documentos = documentos
        self._docs_tokens = [
            tokens(f"{s.titulo} {s.titulo} {s.titulo_padre} {s.texto}") for s in secciones
        ]
        self._tf = [Counter(t) for t in self._docs_tokens]
        self._long = [len(t) for t in self._docs_tokens]
        self._long_media = sum(self._long) / max(len(self._long), 1)
        df = Counter()
        for t in self._docs_tokens:
            df.update(set(t))
        n = len(secciones)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    @classmethod
    def cargar(cls, ruta_indice: Path = config.INDICE_POLITICAS,
               dir_politicas: Path = config.DIR_POLITICAS) -> "IndicePoliticas":
        if not ruta_indice.exists():
            raise ErrorIndicePoliticas(
                f"No existe {ruta_indice.name}. Ejecuta: python scripts/construir_indice_politicas.py")
        datos = json.loads(ruta_indice.read_text(encoding="utf-8"))
        problemas = []
        for doc in datos["documentos"]:
            pdf = dir_politicas / doc["archivo"]
            if not pdf.exists():
                problemas.append(f"Falta el PDF {doc['archivo']}")
            elif sha256(pdf) != doc["sha256"]:
                problemas.append(f"El PDF {doc['archivo']} cambió; reconstruye el índice de políticas")
        if problemas:
            raise ErrorIndicePoliticas("; ".join(problemas))
        secciones = [Seccion(**s) for s in datos["secciones"]]
        return cls(secciones, datos["documentos"])

    def puntajes(self, consulta: str) -> list[float]:
        q = tokens(consulta)
        salida = []
        for tf, largo in zip(self._tf, self._long):
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self._idf[t] * f * (self.K1 + 1) / (
                        f + self.K1 * (1 - self.B + self.B * largo / self._long_media))
            salida.append(s)
        return salida

    def cobertura(self, consulta: str, i: int) -> float:
        """Fracción de términos de la consulta que aparecen en la sección i."""
        q = set(tokens(consulta))
        return len([t for t in q if t in self._tf[i]]) / max(len(q), 1)

    def buscar(self, consulta: str, k: int = 4) -> list[tuple[Seccion, float]]:
        """Devuelve secciones relevantes o lista vacía si nada es suficientemente relevante.

        Criterio calibrado con 20 preguntas relevantes y 10 irrelevantes (tests/test_politicas.py):
        la mejor sección debe tener (puntaje ≥ 4 y cobertura ≥ 60 %) o (puntaje ≥ 8 y cobertura ≥ 50 %).
        """
        p = self.puntajes(consulta)
        orden = sorted(range(len(p)), key=lambda i: p[i], reverse=True)
        if not orden:
            return []
        mejor = orden[0]
        cob = self.cobertura(consulta, mejor)
        if not ((p[mejor] >= 4 and cob >= 0.6) or (p[mejor] >= 8 and cob >= 0.5)):
            return []
        piso = max(3.0, 0.35 * p[mejor])
        return [(self.secciones[i], round(p[i], 3)) for i in orden[:k] if p[i] >= piso]
