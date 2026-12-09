"""Utilidades de texto en español: normalización, tokenización y números."""
from __future__ import annotations

import re
import unicodedata

STOPWORDS = {
    "a", "al", "algo", "como", "con", "cual", "cuales", "cuando", "cuanto", "cuanta", "cuantos",
    "cuantas", "de", "del", "dice", "donde", "el", "ella", "en", "es", "esta", "este", "esto",
    "hay", "la", "las", "le", "lo", "los", "mas", "me", "mi", "mis", "o", "para", "pero", "por",
    "que", "qué", "se", "segun", "si", "sin", "sobre", "su", "sus", "un", "una", "uno", "unos",
    "y", "ya", "debo", "debe", "puedo", "puede", "hacer", "hago", "tengo", "tiene", "son", "ser",
    "politica", "politicas", "documento", "documentos", "tienda", "tiendas", "nuestra", "nuestro",
    "cosa", "cosas", "favor", "quiero", "saber", "dime", "decir",
}

# Sinónimos coloquiales -> término que aparece en los documentos.
SINONIMOS = {
    "devolver": "devolucion", "regresar": "devolucion", "regresa": "devolucion",
    "reembolsar": "reembolso", "licuadora": "electrodomesticos", "licuadoras": "electrodomesticos",
    "tostador": "electrodomesticos", "plancha": "electrodomesticos", "cafetera": "electrodomesticos",
    "vencer": "caducidad", "vencido": "caducidad", "vencida": "caducidad", "caducar": "caducidad",
    "caducado": "caducidad", "caducada": "caducidad", "apagon": "energia", "luz": "energia",
    "abrir": "apertura", "cerrar": "cierre", "refri": "refrigerados", "refris": "refrigerados",
    "refrigerador": "refrigerados", "refrigeradores": "refrigerados", "obra": "obras",
    "remodelacion": "remodelaciones", "lacteo": "lacteos", "leche": "lacteos",
    "perdida": "merma", "perdidas": "merma",
}

_NUM_PALABRAS = {
    "cero": 0, "uno": 1, "una": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
    "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
    "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21, "veintidos": 22,
    "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100,
    "ciento": 100, "mil": 1000,
}


def sin_acentos(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalizar(texto: str) -> str:
    return sin_acentos(texto).lower()


def raiz(token: str) -> str:
    """Raíz por truncamiento a 5 letras tras quitar plurales (simple y robusto en español)."""
    if len(token) > 4 and token.endswith("es"):
        token = token[:-2]
    elif len(token) > 3 and token.endswith("s"):
        token = token[:-1]
    return token[:5]


def tokens(texto: str, *, quitar_stopwords: bool = True, sinonimos: bool = True) -> list[str]:
    salida = []
    for t in re.findall(r"[a-z0-9]+", normalizar(texto)):
        if quitar_stopwords and t in STOPWORDS:
            continue
        if sinonimos and t in SINONIMOS:
            t = SINONIMOS[t]
        salida.append(raiz(t))
    return salida


# Un número no puede ir pegado a letras: "T04", "SKU-1001" o "P15" son identificadores, no cifras.
_RE_NUMERO = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![A-Za-z])")


def numeros_en(texto: str) -> set[float]:
    """Números escritos con dígitos (acepta separador de miles con coma)."""
    valores = set()
    for m in _RE_NUMERO.findall(texto):
        try:
            valores.add(float(m.replace(",", "")))
        except ValueError:
            pass
    return valores


def numeros_en_palabras(texto: str) -> set[float]:
    """Números escritos con palabras ('cinco días', 'cuarenta y ocho horas')."""
    palabras = re.findall(r"[a-z]+", normalizar(texto))
    valores: set[float] = set()
    i = 0
    while i < len(palabras):
        p = palabras[i]
        if p in _NUM_PALABRAS:
            valor = _NUM_PALABRAS[p]
            # "cuarenta y ocho"
            if (i + 2 < len(palabras) and palabras[i + 1] == "y"
                    and palabras[i + 2] in _NUM_PALABRAS and valor >= 20
                    and _NUM_PALABRAS[palabras[i + 2]] < 10):
                valor += _NUM_PALABRAS[palabras[i + 2]]
                i += 2
            # "cincuenta mil"
            if i + 1 < len(palabras) and palabras[i + 1] == "mil" and p != "mil":
                valor *= 1000
                i += 1
            valores.add(float(valor))
        i += 1
    return valores


def contiene_digitos(texto: str) -> bool:
    return bool(re.search(r"\d", texto))
