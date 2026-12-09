# Documento de decisiones

Nombre: Diego Alejandro Calvario Aceves
Fecha: 08/12/2026
Repositorio: 
Proveedor y modelos usados: Google - gemini-3.5-flash-lite

Llena cada sección en 3 a 5 líneas. No hace falta que sea prosa pulida; nos interesa el razonamiento.

## 1. Qué construí y por qué en ese orden
Construí primero los datos, tomé copias de los datos principales para asegurar la integridad de la fuente, después hice las consultas en pandas directo a los csv, sin darle los datos al modelo, agregué tests, después procesé los pdfs de políticas, haciendo un buscador que normaliza los datos y agrega un umbral de relevancia. Al final agregué el modelo de Gemini que solo transforma lo que el usuario quiere en la consulta que se va a hacer en el buscador o en los csv. Finalmente la interfaz con Streamlit con tests integrados para asegurar su funcionamiento. Fui trabajando de lo más importante a lo menos importante para el cliente, los datos que es la base de todo y al final el modelo al que le podemos dar más confianza ya que no le dimos tanta responsabilidad.

## 2. Qué decidí no hacer
Decidí mantener la integridad de los datos, no dejar que el modelo maneje información internamente, que solo elija funciones con parámetros cerrados. También se pudo haber elegido usar embeddings o una base de datos para los datos, pero debido a la cantidad de datos decidí que solo implementara un buscador por secciones sencillo. Se pudo haber utilizado un contenedor de docker para la revisión, pero decidí que fuera un contenedor más sencillo en el que se pudiera solo instalar las librerías y correr.

## 3. Cómo sé que funciona
Sé que funciona porque agregué diferentes tests para asegurarme que la aplicación funciona sin problemas, además hay tests para revisar la integridad de los datos. Con las herramientas usadas me aseguro de que los datos no llegan al modelo. También le pedí a Claude que hiciera preguntas de evaluación que debe rechazar o responder para verificar. 

## 4. Costo por interacción y cómo lo medí
Le pedí a Claude que mostrara el número de tokens por llamada en la interfaz, con el número de tokens utilizados en promedio medí cuanto cobra Gemini por token de entrada y de salida lo que me dió aproximadamente un costo de $3.37 por cada 1000 preguntas, para este proyecto se usó el plan gratuito así que no hubo costo, pero ese sería el costo si no se utilizara de esta forma. Le pedí a Claude que lo midiera ahora con el usage_metadata y tuve valores similares.

## 5. Qué haría con dos semanas más
Podría disminuir el costo para las llamadas del modelo guardando las instrucciones en caché, le añadiría advertencias o alarmas dependiendo de los datos, un dashboard para visibilizar los datos en la misma aplicación y que se pueda hacer preguntas sobre el dashboard, agregar espacio para subir nuevas versionea de las políticas o actualizar el inventario, que haya feedback de parte de los usuarios para tener una métrica de cómo está funcionando el modelo. Son algunas que me vienen a la mente.
