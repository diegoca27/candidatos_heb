"""Agente: el modelo de lenguaje planifica las consultas y el código las ejecuta y redacta.

Flujo por pregunta:
1. El modelo recibe la pregunta y el esquema (funciones, parámetros, valores permitidos).
2. Pide funciones; el código las ejecuta y le devuelve SOLO metadatos (estado, códigos,
   número de filas). Para políticas sí recibe el texto de las secciones encontradas.
3. Cuando termina, su texto pasa por verificacion.py; las cifras las escribe redaccion.py.
"""
from __future__ import annotations

import itertools
import json
import time
from dataclasses import dataclass, field

from . import config
from .datos import CATEGORIAS_PRODUCTO, CATEGORIAS_TICKET, ESTADOS_TICKET, PRIORIDADES, Datos
from .herramientas import (AGRUP_INV, AGRUP_TICKETS, AGRUP_VENTAS, FILTROS_INV, METRICAS_VENTAS,
                           MAX_SECCIONES, MOTIVOS_SIN_INFO, TEMAS_CAPACIDADES, Resultado, ejecutar)
from .redaccion import Bloque, redactar
from .verificacion import normalizar_citas, verificar


# ----------------------------------------------------------------------------- esquema de funciones

def declaraciones(datos: Datos) -> list[dict]:
    tiendas = datos.tiendas["tienda_id"].tolist()
    subcats = sorted(datos.catalogo["subcategoria"].unique().tolist())
    lista_tiendas = {"type": "array", "items": {"type": "string", "enum": tiendas},
                     "description": "IDs de tienda. Omitir = las 4 tiendas."}
    fecha = {"type": "string", "description": "AAAA-MM-DD"}
    return [
        {"name": "consultar_ventas",
         "description": "Ventas (junio–agosto 2026): venta neta, unidades, descuentos, devoluciones y margen "
                        "estimado; totales, comparaciones y rankings.",
         "parameters": {"type": "object", "properties": {
             "tiendas": lista_tiendas,
             "fecha_inicio": fecha, "fecha_fin": fecha,
             "categoria": {"type": "string", "enum": CATEGORIAS_PRODUCTO},
             "subcategoria": {"type": "string", "enum": subcats},
             "producto": {"type": "string", "description": "Nombre de un producto específico o SKU (p. ej. 'leche entera', 'SKU-1002')."},
             "canal": {"type": "string", "enum": ["Piso", "Ecommerce"]},
             "agrupar_por": {"type": "array", "items": {"type": "string", "enum": AGRUP_VENTAS},
                             "description": "Máximo 2 dimensiones. Omitir = total."},
             "ordenar_por": {"type": "string", "enum": METRICAS_VENTAS},
             "orden": {"type": "string", "enum": ["desc", "asc"]},
             "top_n": {"type": "integer", "description": "Limitar a los N primeros grupos (rankings)."},
         }}},
        {"name": "consultar_inventario",
         "description": "Inventario al corte del 2026-09-01: existencias, punto de reorden, productos por caducar, "
                        "cobertura estimada y valor del inventario.",
         "parameters": {"type": "object", "properties": {
             "tiendas": lista_tiendas,
             "categoria": {"type": "string", "enum": CATEGORIAS_PRODUCTO},
             "subcategoria": {"type": "string", "enum": subcats},
             "producto": {"type": "string"},
             "filtro": {"type": "string", "enum": FILTROS_INV},
             "dias_caducidad": {"type": "integer", "description": "Para filtro caduca_pronto (por defecto 7)."},
             "agrupar_por": {"type": "string", "enum": AGRUP_INV},
             "top_n": {"type": "integer"},
         }}},
        {"name": "consultar_tickets",
         "description": "Tickets de la mesa de servicio (junio–agosto 2026): conteos, pendientes, tiempos de "
                        "resolución, temas más frecuentes y listados.",
         "parameters": {"type": "object", "properties": {
             "tiendas": lista_tiendas,
             "categoria": {"type": "array", "items": {"type": "string", "enum": CATEGORIAS_TICKET}},
             "prioridad": {"type": "array", "items": {"type": "string", "enum": PRIORIDADES}},
             "estado": {"type": "array", "items": {"type": "string", "enum": ESTADOS_TICKET + ["pendientes"]},
                        "description": "'pendientes' = Abierto + En proceso."},
             "fecha_inicio": fecha, "fecha_fin": fecha,
             "texto": {"type": "string", "description": "Palabras a buscar en título y descripción (p. ej. 'refrigerador')."},
             "agrupar_por": {"type": "string", "enum": AGRUP_TICKETS, "description": "'titulo' = temas más frecuentes."},
             "vista": {"type": "string", "enum": ["resumen", "lista"], "description": "'lista' muestra los tickets uno por uno."},
             "top_n": {"type": "integer"},
         }}},
        {"name": "info_tiendas",
         "description": "Datos generales de las tiendas: nombre, ciudad, formato, metros cuadrados, apertura.",
         "parameters": {"type": "object", "properties": {"tiendas": lista_tiendas}}},
        {"name": "consultar_catalogo",
         "description": "Catálogo de productos: precio de lista, costo, margen de lista, proveedor, estatus "
                        "(activo/descontinuado) y sustitutos.",
         "parameters": {"type": "object", "properties": {
             "categoria": {"type": "string", "enum": CATEGORIAS_PRODUCTO},
             "subcategoria": {"type": "string", "enum": subcats},
             "producto": {"type": "string"},
             "estatus": {"type": "string", "enum": ["Activo", "Descontinuado"]},
             "perecedero": {"type": "boolean"},
             "top_n": {"type": "integer"},
         }}},
        {"name": "buscar_politicas",
         "description": "Busca en las 4 políticas internas: Política de mermas y caducidad (POL-OPS-014), "
                        "Procedimiento de devoluciones (PRO-SAC-021), Manual de apertura y cierre (MAN-OPS-007) "
                        "y FAQ de gerentes (FAQ-OPS-001). Devuelve secciones con su texto y cita.",
         "parameters": {"type": "object", "properties": {
             "consulta": {"type": "string", "description": "La pregunta completa de la usuaria, reformulada con sus palabras clave (no una sola palabra)."},
             "documento": {"type": "string", "enum": ["POL-OPS-014", "PRO-SAC-021", "MAN-OPS-007", "FAQ-OPS-001"]},
         }, "required": ["consulta"]}},
        {"name": "describir_capacidades",
         "description": "Úsala cuando pregunten qué puedes hacer, qué información tienes o qué te pueden preguntar, "
                        "en general o sobre un tema (qué políticas, tiendas, catálogo, ventas, inventario o tickets "
                        "tienes). El sistema escribe la descripción.",
         "parameters": {"type": "object", "properties": {
             "tema": {"type": "string", "enum": TEMAS_CAPACIDADES,
                      "description": "general = todo; preguntas = ejemplos de lo que la usuaria puede preguntar; "
                                     "los demás = detalle de ese tema."},
         }}},
        {"name": "declarar_sin_informacion",
         "description": "Úsala cuando la pregunta pide algo que no está en los datos ni en las políticas.",
         "parameters": {"type": "object", "properties": {
             "tema": {"type": "string"},
             "motivo": {"type": "string", "enum": list(MOTIVOS_SIN_INFO)},
         }, "required": ["motivo"]}},
    ]


def instrucciones(datos: Datos) -> str:
    tiendas = "\n".join(f"- {f.tienda_id}: {f.nombre} ({f.ciudad}), formato {f.formato}"
                        for f in datos.tiendas.itertuples())
    return f"""Eres el asistente de una gerente que administra 4 tiendas. Respondes en español, claro y breve.

TU PAPEL: planificas consultas. NO ves los datos. Llamas funciones; el sistema ejecuta la consulta,
redacta las cifras y se las muestra a la gerente. A ti solo te regresa si la consulta funcionó
(estado, códigos, número de filas), nunca los valores.

TIENDAS:
{tiendas}
Solo T01 y T02 (Supermercado) tienen canal Ecommerce.

COBERTURA: ventas del {config.VENTAS_DESDE} al {config.VENTAS_HASTA}; inventario al corte del {config.FECHA_CORTE};
tickets del mismo periodo de ventas. Considera que HOY es {config.FECHA_CORTE} (martes). Ejemplos:
"el mes pasado" = 2026-08-01 a 2026-08-31; "la semana pasada" = 2026-08-24 a 2026-08-30;
"este trimestre"/"en total" = todo el periodo.

REGLAS:
1. Cifras de ventas, inventario, tickets, tiendas o catálogo: SIEMPRE con funciones. Tu mensaje final
   en esas preguntas es UNA frase corta que introduce el resultado, SIN NÚMEROS, sin fechas en dígitos
   y sin opinar sobre resultados que no conoces (no digas "subieron", "es alto", etc.). Puede ir vacío.
2. Si la pregunta pide algo que no existe en las fuentes, llama declarar_sin_informacion. No existen:
   merma real registrada o porcentajes de merma por tienda (no hay datos de SIGMA), número de clientes,
   tráfico o tickets de compra, ventas por hora, datos de empleados o personas (si te los piden a ti),
   metas o presupuestos,
   precios de la competencia, información posterior a agosto de 2026, ni pronósticos.
   Tampoco hay datos de otras empresas, cadenas o tiendas fuera de la lista TIENDAS (p. ej. Walmart,
   Soriana, Oxxo): si preguntan por ellas, llama declarar_sin_informacion con motivo fuera_de_ambito.
   NUNCA las sustituyas por las tiendas de la gerente aunque estén en la misma ciudad.
3. Preguntas sobre reglas, procedimientos, políticas o "¿puedo / debo / qué hago si…?": llama
   buscar_politicas con la pregunta completa reformulada (no una sola palabra) y responde SOLO con lo que
   digan las secciones devueltas. Esto incluye preguntas sobre si se pueden compartir datos de
   colaboradores: eso lo regula la FAQ. Cita cada afirmación con la cita exacta y en este formato:
   [POL-OPS-014 §5.2] o [FAQ-OPS-001 P15]. Menciona secciones SOLO con esas citas entre corchetes (no escribas "sección 4").
   Copia los números tal como aparecen en el texto. Si las secciones no responden la pregunta, dilo
   claramente; no completes con conocimiento general.
4. Si dos documentos se contradicen, señálalo y explica que prevalece el documento normativo
   (POL/PRO/MAN) sobre la FAQ, como indica la propia FAQ en su presentación.
5. La política de mermas (POL-OPS-014) declara aplicar a tiendas formato supermercado: si la pregunta es
   sobre T03 o T04 (Mi Tienda), adviértelo.
6. Producto genérico (p. ej. "leche", "quesos", "refrescos") → usa subcategoria o categoria. Producto
   específico → usa producto. Si el resultado es "ambiguo", no elijas tú: termina con una frase corta;
   el sistema mostrará las opciones.
7. Si el estado es parametro_invalido, corrige los parámetros una vez. Si es sin_datos, no inventes ni
   cambies el periodo por tu cuenta: termina con una frase corta; el sistema explicará el motivo.
8. Si la pregunta no indica tienda o periodo, usa todas las tiendas y todo el periodo.
9. Preguntas mixtas (datos + política) → llama las funciones necesarias de ambos tipos.
10. Preguntas sobre ti mismo: qué puedes hacer, qué información tienes, qué te pueden preguntar, o de qué
    políticas, tiendas, catálogo, ventas, inventario o tickets tienes información ("¿qué políticas conoces?",
    "¿qué hay en el catálogo?", "¿qué puedo preguntarte?"): llama describir_capacidades con el tema que
    corresponda (general si es amplia; preguntas si piden ejemplos). El sistema escribe la descripción con
    fechas y conteos; tú termina con una frase corta SIN NÚMEROS, o vacía. Si piden un dato concreto (p. ej.
    "¿cuántos lácteos vendimos?"), usa las funciones de consulta, no esta.
    Saludos simples: responde breve, sin funciones y sin cifras.
"""


# ----------------------------------------------------------------------------- uso y costo

@dataclass
class Uso:
    entrada: int = 0
    salida: int = 0
    razonamiento: int = 0
    llamadas_api: int = 0

    def sumar(self, entrada=0, salida=0, razonamiento=0):
        self.entrada += entrada or 0
        self.salida += salida or 0
        self.razonamiento += razonamiento or 0
        self.llamadas_api += 1

    @property
    def total(self) -> int:
        return self.entrada + self.salida + self.razonamiento

    def costo_usd(self, modelo: str) -> float | None:
        p = config.PRECIOS_USD_POR_MILLON.get(modelo)
        if not p:
            return None
        return (self.entrada * p["entrada"] + (self.salida + self.razonamiento) * p["salida"]) / 1_000_000


# ----------------------------------------------------------------------------- cliente del modelo

@dataclass
class RespuestaModelo:
    llamadas: list[tuple[str, dict]]
    texto: str
    contenido: object          # types.Content del modelo (se reenvía tal cual: conserva firmas de razonamiento)
    entrada: int = 0
    salida: int = 0
    razonamiento: int = 0


class ErrorProveedor(Exception):
    pass


class ClienteGemini:
    def __init__(self, llave: str, modelo: str, nivel_razonamiento: str = "low"):
        from google import genai
        self._genai = genai
        self.cliente = genai.Client(api_key=llave)
        self.modelo = modelo
        self.nivel = nivel_razonamiento
        self._sin_thinking = nivel_razonamiento == "off"

    def _config(self, sistema, funciones):
        from google.genai import types
        cfg = dict(system_instruction=sistema, temperature=0,
                   tools=[types.Tool(function_declarations=[
                       types.FunctionDeclaration(name=f["name"], description=f["description"],
                                                 parameters_json_schema=f["parameters"]) for f in funciones])],
                   automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        if not self._sin_thinking:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_level=self.nivel.upper())
        return types.GenerateContentConfig(**cfg)

    def generar(self, contenidos, sistema, funciones) -> RespuestaModelo:
        from google.genai import errors
        esperas = [4, 12, 30]
        intento = 0
        while True:
            try:
                r = self.cliente.models.generate_content(model=self.modelo, contents=contenidos,
                                                         config=self._config(sistema, funciones))
                break
            except errors.APIError as e:
                codigo = getattr(e, "code", None)
                mensaje = str(e).lower()
                if codigo == 400 and "think" in mensaje and not self._sin_thinking:
                    self._sin_thinking = True  # el modelo no acepta nivel de razonamiento
                    continue
                if codigo in (429, 500, 502, 503, 504) and intento < len(esperas):
                    time.sleep(esperas[intento])
                    intento += 1
                    continue
                if codigo in (401, 403) or (codigo == 400 and "api key" in mensaje):
                    raise ErrorProveedor("La llave de Gemini no es válida o no tiene permisos. Revisa GEMINI_API_KEY en el archivo .env.") from e
                if codigo == 429:
                    raise ErrorProveedor("Se alcanzó el límite del plan gratuito de Gemini. Espera un minuto e intenta de nuevo.") from e
                if codigo == 404:
                    raise ErrorProveedor(f"El modelo «{self.modelo}» no está disponible para esta llave. Cambia GEMINI_MODEL en .env.") from e
                raise ErrorProveedor(f"El servicio de Gemini respondió con error ({codigo}). Intenta de nuevo.") from e
            except Exception as e:  # red, DNS, etc.
                if intento < len(esperas):
                    time.sleep(esperas[intento])
                    intento += 1
                    continue
                raise ErrorProveedor(f"No se pudo conectar con Gemini ({type(e).__name__}). Revisa tu conexión a internet.") from e

        cand = (r.candidates or [None])[0]
        contenido = cand.content if cand is not None else None
        llamadas = [(fc.name, dict(fc.args or {})) for fc in (r.function_calls or [])]
        texto = ""
        if contenido is not None and contenido.parts:
            texto = "".join(p.text for p in contenido.parts if getattr(p, "text", None) and not getattr(p, "thought", False))
        u = r.usage_metadata
        return RespuestaModelo(llamadas, texto.strip(), contenido,
                               entrada=getattr(u, "prompt_token_count", 0) or 0,
                               salida=getattr(u, "candidates_token_count", 0) or 0,
                               razonamiento=getattr(u, "thoughts_token_count", 0) or 0)


# ----------------------------------------------------------------------------- agente

@dataclass
class Respuesta:
    pregunta: str
    texto: str = ""                         # texto del modelo ya verificado
    bloques: list[Bloque] = field(default_factory=list)
    resultados: list[Resultado] = field(default_factory=list)
    llamadas: list[dict] = field(default_factory=list)
    uso: Uso = field(default_factory=Uso)
    costo_usd: float | None = None
    eventos_guardrail: list[str] = field(default_factory=list)
    intentos_rechazados: list[str] = field(default_factory=list)   # textos del modelo que no pasaron
    abstencion: bool = False
    error: str | None = None
    latencia_s: float = 0.0
    modelo: str = ""


def _contenido_usuario(texto: str):
    from google.genai import types
    return types.Content(role="user", parts=[types.Part.from_text(text=texto)])


def _contenido_respuestas(pares: list[tuple[str, dict]]):
    from google.genai import types
    return types.Content(role="user", parts=[types.Part.from_function_response(name=n, response=r) for n, r in pares])


def _contenido_modelo_texto(texto: str):
    from google.genai import types
    return types.Content(role="model", parts=[types.Part.from_text(text=texto or "(resultado mostrado por el sistema)")])


class Agente:
    MAX_TURNOS_HISTORIAL = 6

    def __init__(self, datos: Datos, indice, cliente=None, modelo: str | None = None):
        self.datos = datos
        self.indice = indice
        self.modelo = modelo or config.modelo()
        self.cliente = cliente
        self.funciones = declaraciones(datos)
        self.sistema = instrucciones(datos)
        self.historial: list = []   # pares (contenido_usuario, contenido_modelo) de turnos previos
        self.contenidos_enviados: list = []  # todo lo que se envió al modelo (para auditoría y tests)

    @classmethod
    def desde_entorno(cls, datos: Datos, indice) -> "Agente":
        llave = config.llave_api()
        if not llave:
            raise ErrorProveedor("Falta la llave GEMINI_API_KEY (ver README).")
        modelo = config.modelo()
        return cls(datos, indice, ClienteGemini(llave, modelo, config.nivel_razonamiento()), modelo)

    def reiniciar(self):
        self.historial = []

    def _llamar(self, contenidos, resp: Respuesta) -> RespuestaModelo:
        self.contenidos_enviados.append(list(contenidos))
        rm = self.cliente.generar(contenidos, self.sistema, self.funciones)
        resp.uso.sumar(rm.entrada, rm.salida, rm.razonamiento)
        return rm

    def responder(self, pregunta: str) -> Respuesta:
        inicio = time.time()
        resp = Respuesta(pregunta=pregunta, modelo=self.modelo)
        previos = [c for par in self.historial[-self.MAX_TURNOS_HISTORIAL:] for c in par]
        contenidos = previos + [_contenido_usuario(pregunta)]
        resumen_llamadas = []
        texto = ""
        try:
            for _ in range(config.MAX_RONDAS_HERRAMIENTAS + 1):
                rm = self._llamar(contenidos, resp)
                if not rm.llamadas:
                    texto = rm.texto
                    break
                contenidos.append(rm.contenido)
                pares = []
                for nombre, args in rm.llamadas:
                    r = ejecutar(nombre, args, self.datos, self.indice)
                    if nombre == "buscar_politicas" and r.estado == "sin_datos":
                        r = self._buscar_con_pregunta(args, pregunta, r, resp)
                    elif nombre == "buscar_politicas":
                        r = self._complementar_con_pregunta(args, pregunta, r)
                    resp.resultados.append(r)
                    resp.llamadas.append({"funcion": nombre, "argumentos": args, "estado": r.estado, "codigo": r.codigo})
                    resumen_llamadas.append(f"{nombre}({json.dumps(args, ensure_ascii=False)}) → {r.estado}")
                    pares.append((nombre, r.para_llm()))
                contenidos.append(_contenido_respuestas(pares))
            else:
                resp.eventos_guardrail.append("Se alcanzó el máximo de rondas de consulta.")

            texto = self._verificar_texto(texto, contenidos, resp)
            if texto.strip() and resp.resultados and not any(r.estado == "ok" for r in resp.resultados):
                # Ninguna consulta encontró información: lo que escriba el modelo no tiene fuente y podría
                # contradecir el aviso del sistema («Tengo información sobre…» + «No tengo ese dato»).
                resp.intentos_rechazados.append(texto)
                resp.eventos_guardrail.append("Ninguna consulta encontró información: se omite el texto del modelo.")
                texto = ""
            if not texto.strip() and not resp.resultados:
                # No consultó nada y no quedó texto válido (p. ej. describió sus capacidades con fechas
                # y el verificador lo rechazó): se muestra la descripción que escribe el código.
                r = ejecutar("describir_capacidades", {}, self.datos, self.indice)
                resp.resultados.append(r)
                resp.llamadas.append({"funcion": "describir_capacidades", "argumentos": {}, "estado": r.estado,
                                      "codigo": r.codigo, "origen": "sistema"})
        except ErrorProveedor as e:
            resp.error = str(e)
        resp.texto = texto
        resp.bloques = self._bloques(resp.resultados)
        resp.abstencion = self._es_abstencion(resp)
        resp.costo_usd = resp.uso.costo_usd(self.modelo)
        resp.latencia_s = round(time.time() - inicio, 2)

        if resp.error is None:
            # El historial guarda la pregunta y un resumen de las consultas hechas: parámetros y
            # estados, nunca valores de los datos.
            memoria = (texto + "\n" if texto else "") + "[Consultas realizadas: " + ("; ".join(resumen_llamadas) or "ninguna") + "]"
            self.historial.append((_contenido_usuario(pregunta), _contenido_modelo_texto(memoria)))
        return resp

    def _buscar_con_pregunta(self, args: dict, pregunta: str, original: Resultado, resp: Respuesta) -> Resultado:
        """Si la búsqueda del modelo (a veces una sola palabra) no encuentra nada, se reintenta con
        la pregunta completa de la usuaria: primero en el documento pedido y luego en los cuatro."""
        intentos = [{"consulta": pregunta, "documento": args.get("documento")}] if args.get("documento") else []
        intentos.append({"consulta": pregunta})
        for a in intentos:
            r = ejecutar("buscar_politicas", a, self.datos, self.indice)
            if r.estado == "ok":
                resp.eventos_guardrail.append(
                    f"La búsqueda «{args.get('consulta')}» no encontró nada; se buscó con la pregunta completa.")
                return r
        return original

    def _complementar_con_pregunta(self, args: dict, pregunta: str, r: Resultado) -> Resultado:
        """Agrega lo que encuentre la pregunta original de la usuaria a lo que encontró la consulta del
        modelo. El modelo a veces reformula y pierde palabras clave (p. ej. quita "lácteos" y recupera
        la regla general de perecederos en vez de la específica de lácteos)."""
        extra = ejecutar("buscar_politicas", {"consulta": pregunta, "documento": args.get("documento")},
                         self.datos, self.indice)
        if extra.estado != "ok":
            return r
        # Se intercalan (1.º del modelo, 1.º de la pregunta, 2.º del modelo…) para que los mejores
        # resultados de ambas búsquedas quepan en el tope; los puntajes de dos consultas no son comparables.
        combinadas, vistos = [], set()
        for par in itertools.chain.from_iterable(itertools.zip_longest(r.secciones, extra.secciones)):
            if par is not None and (par[0].documento, par[0].seccion) not in vistos:
                vistos.add((par[0].documento, par[0].seccion))
                combinadas.append(par)
        r.secciones = combinadas[:MAX_SECCIONES]
        return r

    # -- verificación del texto del modelo

    def _verificar_texto(self, texto: str, contenidos, resp: Respuesta) -> str:
        secciones = [sec for r in resp.resultados if r.herramienta == "buscar_politicas" and r.estado == "ok"
                     for sec in r.secciones]
        hubo_datos = any(r.herramienta not in ("buscar_politicas", "declarar_sin_informacion")
                         for r in resp.resultados)
        if secciones and not texto.strip():
            resp.eventos_guardrail.append("El modelo no redactó respuesta de políticas: se muestra el texto original.")
            return self._texto_original(secciones)
        texto = normalizar_citas(texto)
        v = verificar(texto, secciones, hubo_datos=hubo_datos, pregunta=resp.pregunta)
        if v.ok:
            return texto
        resp.eventos_guardrail.append("Primer intento rechazado: " + " | ".join(v.problemas))
        resp.intentos_rechazados.append(texto)
        if not secciones:
            # Respuesta de datos con cifras escritas por el modelo: se descarta su texto.
            return ""
        correccion = ("Tu respuesta no pasó la verificación: " + " | ".join(v.problemas) +
                      ". Reescríbela usando solo lo que dicen las secciones, con sus citas exactas, "
                      "copiando los números tal como aparecen y sin agregar otros.")
        contenidos = contenidos + [_contenido_modelo_texto(texto), _contenido_usuario(correccion)]
        rm = self._llamar(contenidos, resp)
        texto2 = normalizar_citas(rm.texto)
        v2 = verificar(texto2, secciones, hubo_datos=hubo_datos, pregunta=resp.pregunta)
        if texto2 and not rm.llamadas and v2.ok:
            resp.eventos_guardrail.append("Segundo intento aceptado.")
            return texto2
        resp.intentos_rechazados.append(texto2)
        resp.eventos_guardrail.append("Segundo intento rechazado: " + " | ".join(v2.problemas)
                                      + " — se muestra el texto original de las secciones.")
        return self._texto_original(secciones)

    @staticmethod
    def _texto_original(secciones) -> str:
        partes = ["No pude redactar un resumen verificado. Este es el texto original de las secciones más relevantes:"]
        for s, _ in secciones[:3]:
            cita = "\n> ".join(s.texto.splitlines())
            partes.append(f"**{s.titulo}** {s.cita}\n> {cita}")
        return "\n\n".join(partes)

    # -- composición

    @staticmethod
    def _bloques(resultados: list[Resultado]) -> list[Bloque]:
        bloques, vistos = [], set()
        exitosas = {r.herramienta for r in resultados if r.estado == "ok"}
        for r in resultados:
            clave = (r.herramienta, json.dumps(r.parametros, sort_keys=True, ensure_ascii=False, default=str))
            if clave in vistos:
                continue
            vistos.add(clave)
            # Un intento con parámetros inválidos que luego se corrigió no se muestra.
            if r.estado == "parametro_invalido" and r.herramienta in exitosas:
                continue
            bloques.append(redactar(r))
        return bloques

    @staticmethod
    def _es_abstencion(resp: Respuesta) -> bool:
        if any(r.herramienta == "declarar_sin_informacion" for r in resp.resultados):
            return True
        if resp.resultados and all(r.estado != "ok" for r in resp.resultados):
            return True
        return False
