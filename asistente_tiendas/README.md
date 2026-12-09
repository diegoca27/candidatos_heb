# Asistente de tiendas

Chat en español para una gerente que administra 4 tiendas. Responde sobre **ventas, inventario, catálogo y tickets de la mesa de servicio** con cifras calculadas a partir de los datos, y sobre **las 4 políticas internas** citando documento y sección. Cuando no tiene la información, lo dice.

---

## Overview

**El problema.** Una gerente con 4 tiendas quiere preguntar en lenguaje natural qué pasa en ellas y qué dicen las políticas, sin recibir cifras inventadas. Las fuentes son 5 CSV (tiendas, catálogo, ventas jun–ago 2026, inventario al 1-sep-2026 y tickets) y 4 políticas en PDF.

**La solución.** Una app de chat en Streamlit con un modelo de lenguaje (Gemini) que **solo decide qué consultar**:

- **El modelo nunca ve los datos.** Elige una función y sus parámetros (tienda, periodo, categoría…). El código hace la consulta con pandas y escribe las cifras con plantillas fijas. Al modelo solo le regresa si la consulta funcionó.
- **Políticas con cita.** Los PDF están partidos en 108 secciones con un buscador propio. El modelo responde solo con las secciones encontradas y cita cada afirmación como `[POL-OPS-014 §5.2]`. Un verificador rechaza números o citas que no estén en esas secciones.
- **"No sé" antes que inventar.** Si el dato no existe (merma real, clientes, septiembre, otras empresas), lo dice y explica qué sí puede responder.
- **Integridad primero.** Al arrancar se verifican el hash, las filas, los tipos y las llaves de cada archivo. Si algo no cuadra, la app no responde.
- **Transparencia.** Cada respuesta indica de qué archivo, filtros y filas sale, y trae un panel «¿De dónde sale esto?» con las consultas que se hicieron.

**Tecnología.** Python 3.10–3.13 · Streamlit · pandas · Gemini (`google-genai`, plan gratuito) · pypdf · pytest. Sin base de datos ni servicios adicionales.

**Resultados.** 154 pruebas automáticas y una evaluación de 54 preguntas. En la corrida final acertó 54 de 54 (en las corridas anteriores, con menos preguntas, entre 93 % y 100 %); los 12 ejemplos de la app acertaron 36 de 36 en 3 rondas. Costo aproximado: 9,800 tokens y $0.0035 USD por pregunta a precio de lista; $0 en el plan gratuito. Detalle en [Evaluación](#evaluación).

---

## Cómo correrlo

**Necesitas:** Python 3.10 a 3.13 ([python.org](https://www.python.org/downloads/); en Windows marca «Add python.exe to PATH»), conexión a internet, unos 500 MB libres en disco para el entorno virtual y una cuenta de Google para la llave gratuita.

### 1. Descarga el proyecto

```bash
git clone https://github.com/diegoca27/candidatos_heb
cd <carpeta-del-repositorio>
```

También puedes descargar el ZIP desde GitHub (botón **Code → Download ZIP**), descomprimirlo y abrir la carpeta.

### 2. Consigue una llave gratuita de Gemini (2 min)

Entra a <https://aistudio.google.com/apikey>, inicia sesión con tu cuenta de Google y da clic en **Create API key**. No pide tarjeta. Copia la llave.

### 3. Arranca la app

| Sistema | Cómo |
|---|---|
| Windows | Doble clic en `run.bat`, o en una terminal (PowerShell o cmd) dentro de la carpeta: `.\run.bat` |
| macOS / Linux | En una terminal dentro de la carpeta: `bash run.sh` |

La primera vez el script:
1. verifica que tengas Python 3.10 o superior;
2. crea un entorno virtual en `.venv` (no toca tu Python del sistema);
3. instala las dependencias de `requirements.txt` (1–3 min);
4. crea el archivo `.env` a partir de `.env.example` y te avisa que falta la llave;
5. arranca la app y abre el navegador en <http://localhost:8501>. Si ese puerto está ocupado, Streamlit usa otro: entra a la dirección `Local URL` que muestra la terminal.

Deja la terminal abierta mientras usas la app.

### 4. Pega la llave y vuelve a arrancar

Abre el archivo `.env` de la carpeta con cualquier editor de texto (en Windows puede aparecer como «.env», sin nombre antes del punto) y pega la llave después del `=`, sin comillas:

```
GEMINI_API_KEY=tu_llave_aqui
```

Detén la app con **Ctrl+C** en la terminal y vuelve a correr `.\run.bat` / `bash run.sh`. Las siguientes veces arranca en segundos.

Sin llave la app abre igual y muestra estas mismas instrucciones.

### 5. Pregunta

Escribe en el cuadro de abajo o usa los botones de ejemplo que están arriba de él. Para empezar de cero, usa **Nueva conversación** en la barra lateral.

<details>
<summary>Instalación manual (sin los scripts)</summary>

No hace falta activar el entorno: se llama directamente al Python de `.venv`.

Windows (PowerShell o cmd):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m streamlit run app.py
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m streamlit run app.py
```

Pega la llave en `.env` antes del último comando (o después, y reinicia).
</details>

### Correr las pruebas y la evaluación

Con el entorno creado (después del paso 3), en una terminal dentro de la carpeta:

```
# Windows
.venv\Scripts\python -m pytest                        # 154 pruebas, no necesitan llave (~10 s)
.venv\Scripts\python evaluacion\correr_eval.py        # 54 preguntas, necesita llave (~7 min)

# macOS / Linux
.venv/bin/python -m pytest
.venv/bin/python evaluacion/correr_eval.py
```

El reporte de la evaluación queda en `evaluacion/resultados/`.

---

## Qué puedes preguntarle

| Tipo | Ejemplos |
|---|---|
| Ventas | ¿Cuánto vendió cada tienda en agosto? · ¿Cómo van las ventas de leche entera mes a mes? · Top 5 productos en Lácteos |
| Inventario | ¿Qué productos están por debajo del punto de reorden? · ¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos? |
| Tickets | ¿Cuántos tickets críticos o altos siguen pendientes? · ¿De qué se quejan más en Anáhuac? |
| Políticas | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? · ¿Qué hago si se va la luz? |
| Sobre el asistente | ¿Qué puedes hacer? · ¿De qué políticas tienes información? · ¿Qué hay en el catálogo? · ¿Qué puedo preguntarte? → la descripción la escribe el código, con fechas y conteos reales |
| Lo que no sabe | ¿Cuál fue la merma de Anáhuac en julio? → responde que no hay datos de merma registrada |

Cada respuesta muestra la fuente (archivo, filtros, filas usadas, fórmula), avisos relevantes, un panel **«¿De dónde sale esto?»** con las consultas que se hicieron. Arriba del cuadro de texto hay preguntas de ejemplo para probar con un clic. Los tokens y el costo no se muestran en la interfaz; se miden con la evaluación (`evaluacion/correr_eval.py`).

---

## Cómo funciona

```
 Pregunta ──► Gemini (planificador) ──► elige función y parámetros
                    ▲                          │
                    │ solo metadatos           ▼
                    │ (estado, nº de filas)  Herramientas deterministas (pandas)
                    │                          │  ventas · inventario · tickets · catálogo · tiendas
                    └──────────────────────────┤  búsqueda BM25 en políticas
                                               ▼
                         Redacción por plantillas (código) ──► cifras + tabla + fuente
                         Verificador ──► el texto del modelo no puede traer cifras propias
```

**El modelo de lenguaje nunca ve los datos.** Recibe el esquema (funciones, tiendas, categorías y periodo) y decide qué consultar. Las funciones le regresan solo el estado (`ok`, `sin_datos`, `ambiguo`, `parametro_invalido`), códigos de aviso y el número de filas. Las cifras las calcula pandas y las redacta el código con plantillas fijas. Hay un test que confirma que ningún valor de los CSV llega a lo que se envía al modelo.

Las políticas sí se le muestran al modelo (solo las secciones encontradas) para que redacte la respuesta y la cite. El verificador revisa que **cada número** de su respuesta aparezca en esas secciones y que **cada cita** `[CÓDIGO §x]` corresponda a una sección que realmente se recuperó. Si falla, se le pide una corrección. Si vuelve a fallar, se muestra el texto original de la sección en lugar de la paráfrasis.

### Integridad de los datos
- `datos/` y `politicas/` son copias byte a byte del paquete original. `datos_manifest.json` guarda su SHA-256 y su número de filas.
- Al arrancar se valida:
  - hash de cada archivo;
  - columnas y número de filas contra el diccionario;
  - tipos (todo se lee como texto y se convierte explícitamente; un valor no convertible es error);
  - dominios y llaves foráneas;
  - unicidad de llaves;
  - reglas del diccionario (Ecommerce solo en Supermercado, perecederos con caducidad, etc.).

  **Si algo falla, la app no responde** y muestra qué falló.
- No se elimina ninguna fila. Las 409 «llaves repetidas» de ventas son devoluciones (fila negativa del mismo día, tienda, SKU y canal) y se suman.
- `.gitattributes` evita que git cambie los saltos de línea de los CSV al clonar en Windows, lo que alteraría el hash.

---

## Evaluación

- **Pruebas automáticas (sin llave):**

  ```bash
  python -m pytest
  ```

  Son 154 pruebas, entre ellas:
  - carga y detección de archivos alterados, filas faltantes, valores no numéricos y duplicados;
  - conciliación: toda agrupación suma el total;
  - casos trampa;
  - extracción de PDFs;
  - búsqueda (20 consultas relevantes y 10 irrelevantes);
  - verificador;
  - agente con un modelo simulado, incluido el test de no fuga de datos al modelo;
  - interfaz con `streamlit.testing`.

  Los valores de referencia se calculan con la librería estándar `csv`, no con pandas.
- **Set de preguntas (con llave):**

  ```bash
  python evaluacion/correr_eval.py
  ```

  Son 54 preguntas en `evaluacion/preguntas.json`: 23 de cifras, 12 de políticas, 8 que debe rechazar y 11 trampas (incluidas preguntas sobre el propio asistente). Incluyen las 12 preguntas de los botones de ejemplo de la app (`asistente/ejemplos.py`); una prueba automática falla si se agrega un botón que no esté evaluado o cuya respuesta correcta sea «no sé». Los valores esperados vienen de `evaluacion/esperados.py`, calculados sin el código del asistente. Mide:
  - exactitud por tipo;
  - enrutamiento (función y parámetros correctos);
  - abstención correcta;
  - falsas abstenciones;
  - tokens (promedio, mediana y p90);
  - costo y latencia.

  Los resultados quedan en `evaluacion/resultados/`.

---

## Estructura

```
app.py                      interfaz Streamlit
asistente/
  datos.py                  carga de solo lectura + validación de integridad
  herramientas.py           consultas deterministas; separa lo que ve la usuaria de lo que ve el modelo
  redaccion.py              plantillas que escriben cifras y tablas
  politicas.py              PDF → secciones + búsqueda BM25 (sin dependencias pesadas)
  agente.py                 planificador con Gemini (function calling), historial sin valores
  verificacion.py           verificador de cifras y citas
  config.py, texto.py
datos/, politicas/          copias íntegras de los originales
datos_manifest.json         SHA-256 y filas de cada archivo
politicas_index.json        secciones extraídas (se regenera con scripts/construir_indice_politicas.py)
evaluacion/                 preguntas, valores esperados, ejecutor y resultados
tests/                      pruebas automáticas
```

## Configuración opcional (`.env`)

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `GEMINI_API_KEY` | — | Llave de Google AI Studio |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Otro modelo de Gemini |
| `GEMINI_THINKING` | `low` | Nivel de razonamiento: `minimal`, `low`, `medium`, `high` u `off` |