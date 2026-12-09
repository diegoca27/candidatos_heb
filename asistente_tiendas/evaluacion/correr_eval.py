"""Corre el set de preguntas de prueba contra el asistente y calcula métricas.

Uso:
    python evaluacion/correr_eval.py                      # modelo de .env o el predeterminado
    python evaluacion/correr_eval.py --modelo gemini-3.8-flash --pausa 5
    python evaluacion/correr_eval.py --solo c01 p01 a01   # algunas preguntas

Requiere GEMINI_API_KEY. Escribe evaluacion/resultados/<modelo>_<fecha>.json y .md
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "evaluacion"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RAIZ / ".env")

from asistente import config  # noqa: E402
from asistente.agente import Agente, Respuesta  # noqa: E402
from asistente.datos import cargar_datos  # noqa: E402
from asistente.politicas import IndicePoliticas  # noqa: E402
from asistente.texto import normalizar, numeros_en  # noqa: E402
from asistente.verificacion import citas_en  # noqa: E402
from esperados import calcular  # noqa: E402

TOL_REL = 0.005  # 0.5 %


def _texto_salida(r: Respuesta) -> str:
    partes = [r.texto] + [b.markdown for b in r.bloques] + ["\n".join(b.opciones) for b in r.bloques]
    for b in r.bloques:
        if b.tabla is not None:
            partes.append(b.tabla.astype(str).to_string())
    return "\n".join(partes)


def _numeros_salida(r: Respuesta) -> set[float]:
    nums = set()
    for b in r.bloques:
        nums |= numeros_en(b.markdown)
        if b.tabla is not None:
            for c in b.tabla.columns:
                for v in b.tabla[c].tolist():
                    if isinstance(v, (int, float)) and v == v:
                        nums.add(float(v))
    return nums


def _encontrado(valor: float, nums: set[float], exacto: bool) -> bool:
    if exacto:
        return any(abs(n - valor) < 1e-9 for n in nums)
    return any(abs(n - valor) <= max(TOL_REL * abs(valor), 0.01) for n in nums)


def _contiene(texto: str, grupos) -> bool:
    t = normalizar(texto)
    return all(any(normalizar(alt) in t for alt in grupo) for grupo in grupos or [])


def _citas(r: Respuesta) -> set[str]:
    return {f"{d} {s}" if s.startswith("P") else f"{d} §{s}" for d, s in citas_en(r.texto)}


def _enrutamiento(r: Respuesta, q: dict) -> bool | None:
    if "herramienta" not in q:
        return None
    for ll in r.llamadas:
        if ll["funcion"] != q["herramienta"] or ll["estado"] not in ("ok", "ambiguo"):
            continue
        args = ll["argumentos"]
        if all(sorted(args.get(k) or []) == sorted(v) if isinstance(v, list) else args.get(k) == v
               for k, v in (q.get("args") or {}).items()):
            return True
    return False


def evaluar(q: dict, r: Respuesta, esperados: dict) -> dict:
    ev = {"enrutamiento_ok": _enrutamiento(r, q)}
    texto = _texto_salida(r)
    tipo = q["tipo"]
    espera_abstencion = tipo == "abstencion" or q.get("abstencion")
    if r.error:
        ev["correcta"] = False
        ev["detalle"] = f"error: {r.error}"
        return ev
    if espera_abstencion:
        ev["correcta"] = r.abstencion
        ev["detalle"] = "se abstuvo" if r.abstencion else "NO se abstuvo"
        return ev
    ev["falsa_abstencion"] = r.abstencion
    checks = []
    if q.get("valores"):
        nums = _numeros_salida(r)
        faltan = [k for k in q["valores"] if not _encontrado(esperados[k], nums, q.get("exacto", False))]
        ok_valores = not faltan
        if not ok_valores and q.get("acepta_ambiguo") and any(b.opciones for b in r.bloques):
            ok_valores, faltan = True, []
        checks.append(ok_valores)
        if faltan:
            ev["valores_faltantes"] = {k: esperados[k] for k in faltan}
    if q.get("contiene"):
        checks.append(_contiene(texto, q["contiene"]))
        if not checks[-1]:
            ev["no_contiene"] = q["contiene"]
    if q.get("citas"):
        citadas = _citas(r)
        ev["citas_encontradas"] = sorted(citadas)
        checks.append(bool(citadas & set(q["citas"])))
    if q.get("aviso"):
        avisos = [c for res in r.resultados for c, _ in res.advertencias]
        checks.append(q["aviso"] in avisos)
    ev["correcta"] = all(checks) if checks else False
    return ev


def percentil(valores, p):
    if not valores:
        return 0
    v = sorted(valores)
    k = (len(v) - 1) * p
    f = int(k)
    return v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo")
    ap.add_argument("--pausa", type=float, default=3.0, help="segundos entre preguntas (límites del plan gratuito)")
    ap.add_argument("--solo", nargs="*")
    a = ap.parse_args()
    if a.modelo:
        os.environ["GEMINI_MODEL"] = a.modelo

    preguntas = json.loads((RAIZ / "evaluacion" / "preguntas.json").read_text(encoding="utf-8"))
    if a.solo:
        preguntas = [q for q in preguntas if q["id"] in a.solo]
    esperados = calcular()
    datos, indice = cargar_datos(), IndicePoliticas.cargar()
    agente = Agente.desde_entorno(datos, indice)
    modelo = agente.modelo
    print(f"Modelo: {modelo} · {len(preguntas)} preguntas")

    filas = []
    for i, q in enumerate(preguntas):
        agente.reiniciar()
        r = agente.responder(q["pregunta"])
        ev = evaluar(q, r, esperados)
        fila = {
            "id": q["id"], "tipo": q["tipo"], "pregunta": q["pregunta"], **ev,
            "abstencion": r.abstencion, "llamadas": r.llamadas, "texto_modelo": r.texto,
            "salida": [b.markdown for b in r.bloques], "guardrail": r.eventos_guardrail,
            "intentos_rechazados": r.intentos_rechazados, "error": r.error,
            "tokens_entrada": r.uso.entrada, "tokens_salida": r.uso.salida,
            "tokens_razonamiento": r.uso.razonamiento, "tokens_total": r.uso.total,
            "llamadas_api": r.uso.llamadas_api, "costo_usd": r.costo_usd, "latencia_s": r.latencia_s,
        }
        filas.append(fila)
        marca = "OK " if ev["correcta"] else "MAL"
        print(f"[{i + 1:>2}/{len(preguntas)}] {marca} {q['id']} {r.uso.total:>6} tok {r.latencia_s:>5}s  {q['pregunta'][:60]}")
        if not ev["correcta"]:
            print("      ", {k: v for k, v in ev.items() if k != "correcta"}, "| llamadas:", r.llamadas)
        time.sleep(a.pausa)

    def tasa(sel):
        sel = list(sel)
        return (sum(1 for f in sel if f["correcta"]) / len(sel), len(sel)) if sel else (None, 0)

    validas = [f for f in filas if not f["error"]]
    resumen = {
        "modelo": modelo, "fecha": datetime.now().isoformat(timespec="seconds"), "preguntas": len(filas),
        "errores_proveedor": sum(1 for f in filas if f["error"]),
        "exactitud_global": tasa(filas),
        "por_tipo": {t: tasa(f for f in filas if f["tipo"] == t) for t in ("cifra", "politica", "abstencion", "trampa")},
        "enrutamiento": tasa({"correcta": f["enrutamiento_ok"]} for f in filas if f["enrutamiento_ok"] is not None),
        "falsas_abstenciones": sum(1 for f in filas if f.get("falsa_abstencion")),
        # Rechazos del verificador (cifras o citas sin respaldo) vs. texto omitido en respuestas sin información.
        "activaciones_guardrail": sum(1 for f in filas if any("rechazado" in e for e in f["guardrail"])),
        "textos_omitidos": sum(1 for f in filas if any("se omite el texto" in e for e in f["guardrail"])),
        "tokens": {
            "promedio_total": statistics.mean(f["tokens_total"] for f in validas) if validas else 0,
            "mediana_total": statistics.median(f["tokens_total"] for f in validas) if validas else 0,
            "p90_total": percentil([f["tokens_total"] for f in validas], 0.9),
            "promedio_entrada": statistics.mean(f["tokens_entrada"] for f in validas) if validas else 0,
            "promedio_salida": statistics.mean(f["tokens_salida"] for f in validas) if validas else 0,
            "promedio_razonamiento": statistics.mean(f["tokens_razonamiento"] for f in validas) if validas else 0,
            "promedio_llamadas_api": statistics.mean(f["llamadas_api"] for f in validas) if validas else 0,
        },
        "costo_usd_lista": {
            "promedio": statistics.mean(f["costo_usd"] or 0 for f in validas) if validas else 0,
            "p90": percentil([f["costo_usd"] or 0 for f in validas], 0.9),
            "por_1000_preguntas": 1000 * statistics.mean(f["costo_usd"] or 0 for f in validas) if validas else 0,
            "precios": config.PRECIOS_USD_POR_MILLON.get(modelo), "consultados": config.FECHA_CONSULTA_PRECIOS,
        },
        "latencia_s_promedio": statistics.mean(f["latencia_s"] for f in validas) if validas else 0,
        "latencia_s_mediana": statistics.median(f["latencia_s"] for f in validas) if validas else 0,
    }

    salida = RAIZ / "evaluacion" / "resultados"
    salida.mkdir(parents=True, exist_ok=True)
    # Con segundos y sufijo para corridas parciales: una corrida nunca sobrescribe a otra.
    nombre = f"{modelo}_{datetime.now():%Y%m%d_%H%M%S}" + ("_parcial" if a.solo else "")
    (salida / f"{nombre}.json").write_text(json.dumps({"resumen": resumen, "detalle": filas}, ensure_ascii=False,
                                                      indent=1, default=str), encoding="utf-8")
    md = _markdown(resumen, filas)
    (salida / f"{nombre}.md").write_text(md, encoding="utf-8")
    print("\n" + md.split("## Detalle")[0])
    print(f"Resultados: evaluacion/resultados/{nombre}.md")


def _pct(t):
    v, n = t
    return "—" if v is None else f"{100 * v:.0f} % ({round(v * n)}/{n})"


def _markdown(s: dict, filas: list) -> str:
    t, c = s["tokens"], s["costo_usd_lista"]
    lineas = [
        f"# Evaluación — {s['modelo']} — {s['fecha']}", "",
        "| Métrica | Valor |", "|---|---|",
        f"| Exactitud global | {_pct(s['exactitud_global'])} |",
        *[f"| {k.capitalize()} | {_pct(v)} |" for k, v in s["por_tipo"].items()],
        f"| Enrutamiento (función y parámetros correctos) | {_pct(s['enrutamiento'])} |",
        f"| Falsas abstenciones | {s['falsas_abstenciones']} |",
        f"| Respuestas con un intento rechazado por el verificador | {s['activaciones_guardrail']} |",
        f"| Respuestas sin información donde se omitió el texto del modelo | {s.get('textos_omitidos', 0)} |",
        f"| Errores del proveedor | {s['errores_proveedor']} |",
        f"| Tokens por interacción (promedio / mediana / p90) | {t['promedio_total']:,.0f} / {t['mediana_total']:,.0f} / {t['p90_total']:,.0f} |",
        f"| Entrada / salida / razonamiento (promedio) | {t['promedio_entrada']:,.0f} / {t['promedio_salida']:,.0f} / {t['promedio_razonamiento']:,.0f} |",
        f"| Llamadas al modelo por interacción | {t['promedio_llamadas_api']:.2f} |",
        f"| Costo por interacción a precio de lista (prom. / p90) | ${c['promedio']:.6f} / ${c['p90']:.6f} USD |",
        f"| Costo por 1,000 preguntas a precio de lista | ${c['por_1000_preguntas']:.2f} USD |",
        f"| Latencia mediana / promedio | {s['latencia_s_mediana']:.1f} s / {s['latencia_s_promedio']:.1f} s "
        "(el promedio incluye esperas por el límite de solicitudes del plan gratuito) |", "",
        f"Precios de lista usados: {c['precios']} USD por 1M tokens (consultados {c['consultados']}). "
        "En el plan gratuito el costo real fue $0.", "",
        "## Detalle", "", "| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |", "|---|---|---|---|---|---|---|",
    ]
    for f in filas:
        obs = f.get("error") or "; ".join(
            f"{k}: {v}" for k, v in f.items() if k in ("valores_faltantes", "no_contiene", "detalle") and v)
        ruta = "—" if f["enrutamiento_ok"] is None else ("sí" if f["enrutamiento_ok"] else "no")
        lineas.append(f"| {f['id']} | {f['tipo']} | {'✅' if f['correcta'] else '❌'} | {ruta} | "
                      f"{f['tokens_total']:,} | {f['pregunta']} | {obs} |")
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    main()
