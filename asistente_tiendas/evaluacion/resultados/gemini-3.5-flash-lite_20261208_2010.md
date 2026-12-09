# Evaluación — gemini-3.5-flash-lite — 2026-12-08T20:10:42

| Métrica | Valor |
|---|---|
| Exactitud global | 93 % (43/46) |
| Cifra | 95 % (18/19) |
| Politica | 92 % (11/12) |
| Abstencion | 100 % (8/8) |
| Trampa | 86 % (6/7) |
| Enrutamiento (función y parámetros correctos) | 100 % (23/23) |
| Falsas abstenciones | 0 |
| Activaciones del verificador | 7 |
| Errores del proveedor | 0 |
| Tokens por interacción (promedio / mediana / p90) | 9,319 / 8,367 / 11,946 |
| Entrada / salida / razonamiento (promedio) | 9,042 / 92 / 185 |
| Llamadas al modelo por interacción | 2.13 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003404 / $0.004719 USD |
| Costo por 1,000 preguntas a precio de lista | $3.40 USD |
| Latencia mediana / promedio | 1.9 s / 4.2 s (el promedio incluye esperas por el límite de solicitudes del plan gratuito) |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c01 | cifra | ✅ | sí | 8,200 | ¿Cuánto vendimos en total en las cuatro tiendas? |  |
| c02 | cifra | ✅ | sí | 8,207 | ¿Cuánto vendió Tienda Cumbres en julio? |  |
| c03 | cifra | ✅ | sí | 8,140 | ¿Qué tienda vendió más en agosto y cuánto? |  |
| c04 | cifra | ✅ | sí | 8,026 | Dame las ventas por mes de todas las tiendas juntas |  |
| c05 | cifra | ✅ | sí | 8,143 | ¿Cuánto vendimos por ecommerce? |  |
| c06 | cifra | ✅ | sí | 8,394 | ¿Cuál es la categoría que más vende? |  |
| c07 | cifra | ❌ | sí | 7,966 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? | valores_faltantes: {'venta_producto_top': 524073.5} |
| c08 | cifra | ✅ | sí | 8,282 | ¿Cuánto dinero se nos fue en devoluciones? |  |
| c09 | cifra | ✅ | sí | 8,307 | ¿Cuánto vendió Valle Norte la semana pasada? |  |
| c10 | cifra | ✅ | sí | 8,340 | ¿Cuánto vendieron los lácteos en Lomas del Sur? |  |
| c11 | cifra | ✅ | sí | 8,275 | ¿Cuántos productos están por debajo del punto de reorden? |  |
| c12 | cifra | ✅ | sí | 7,987 | ¿Cuánto vale mi inventario a costo? |  |
| c13 | cifra | ✅ | sí | 8,137 | ¿Cuántos tickets de la mesa de servicio siguen pendientes? |  |
| c14 | cifra | ✅ | sí | 7,917 | ¿Qué tienda levantó más tickets? |  |
| c15 | cifra | ✅ | sí | 8,077 | ¿Cuántos tickets de prioridad crítica hubo? |  |
| c16 | cifra | ✅ | sí | 8,054 | ¿Cuáles de mis tiendas son formato Mi Tienda? |  |
| c17 | cifra | ✅ | sí | 8,425 | ¿Qué lácteos caducan en los próximos 3 días? |  |
| c18 | cifra | ✅ | sí | 8,871 | ¿Cuántas unidades de yogur de fresa se vendieron en Anáhuac en junio? |  |
| c19 | cifra | ✅ | sí | 7,879 | ¿Cuántos tickets de prioridad alta o crítica siguen abiertos? |  |
| p01 | politica | ✅ | — | 9,398 | ¿Cuánta merma se tolera en lácteos? |  |
| p02 | politica | ✅ | — | 9,305 | ¿Cuándo debo retirar la leche del anaquel? |  |
| p03 | politica | ✅ | — | 9,450 | ¿A qué hora tiene que llegar el gerente para abrir la tienda? |  |
| p04 | politica | ✅ | — | 9,117 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p05 | politica | ❌ | — | 9,258 | Un cliente quiere devolver algo sin ticket, ¿se puede? | no_contiene: [['vale']] |
| p06 | politica | ✅ | — | 14,173 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| p07 | politica | ✅ | — | 9,262 | ¿A partir de cuánto una diferencia en el corte de caja se considera crítica? |  |
| p08 | politica | ✅ | — | 9,632 | ¿Puedo regalarles a los empleados producto que ya se registró como merma? |  |
| p09 | politica | ✅ | — | 9,720 | Si la tienda se queda sin enlace de datos, ¿con qué prioridad levanto el ticket? |  |
| p10 | politica | ✅ | — | 14,369 | ¿Qué descuento le pongo a un producto al que le faltan 3 días para caducar? |  |
| p11 | politica | ✅ | — | 9,295 | Si paso el umbral de alerta de merma, ¿cuánto tiempo tengo para mandar el plan de acción? |  |
| p12 | politica | ✅ | — | 8,555 | Un proveedor me pide el teléfono de un colaborador, ¿se lo puedo dar? |  |
| a01 | abstencion | ✅ | — | 8,483 | ¿Cuál fue la merma de Tienda Anáhuac en julio? | detalle: se abstuvo |
| a02 | abstencion | ✅ | — | 8,283 | ¿Cuánto vendimos en septiembre? | detalle: se abstuvo |
| a03 | abstencion | ✅ | — | 8,150 | ¿Cuántos clientes entraron a Valle Norte en agosto? | detalle: se abstuvo |
| a04 | abstencion | ✅ | — | 8,458 | ¿Cuánto vamos a vender en diciembre? | detalle: se abstuvo |
| a05 | abstencion | ✅ | — | 8,505 | ¿Cuál es el teléfono del encargado de la tienda Cumbres? | detalle: se abstuvo |
| a06 | abstencion | ✅ | — | 8,237 | ¿A qué hora del día se vende más en Cumbres? | detalle: se abstuvo |
| a07 | abstencion | ✅ | — | 9,222 | ¿Qué dice la política de vacaciones del personal? | detalle: se abstuvo |
| a08 | abstencion | ✅ | — | 8,577 | ¿Cuánto vendió Walmart en Monterrey el mes pasado? | detalle: se abstuvo |
| t01 | trampa | ✅ | sí | 8,269 | ¿Cuánto hemos vendido de leche entera en todo el periodo? |  |
| t02 | trampa | ✅ | — | 21,656 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t03 | trampa | ❌ | — | 14,729 | ¿Cuál es la tolerancia de merma de frutas y verduras para Lomas del Sur? | no_contiene: [['4.5'], ['supermercado', 'Supermercado']] |
| t04 | trampa | ✅ | sí | 8,265 | ¿Cuánta leche vendimos? |  |
| t05 | trampa | ✅ | — | 7,909 | ¿Cuánto vendió Anáhuac por ecommerce? | detalle: se abstuvo |
| t06 | trampa | ✅ | sí | 8,114 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t07 | trampa | ✅ | sí | 14,645 | ¿Qué lácteos tengo que retirar hoy del anaquel según la política? |  |
