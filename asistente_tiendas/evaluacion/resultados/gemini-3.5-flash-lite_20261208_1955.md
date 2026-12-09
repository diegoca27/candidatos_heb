# Evaluación — gemini-3.5-flash-lite — 2026-12-08T19:55:08

| Métrica | Valor |
|---|---|
| Exactitud global | 93 % (43/46) |
| Cifra | 100 % (19/19) |
| Politica | 83 % (10/12) |
| Abstencion | 100 % (8/8) |
| Trampa | 86 % (6/7) |
| Enrutamiento (función y parámetros correctos) | 100 % (23/23) |
| Falsas abstenciones | 2 |
| Activaciones del verificador | 7 |
| Errores del proveedor | 0 |
| Tokens por interacción (promedio / mediana / p90) | 9,708 / 8,167 / 14,122 |
| Entrada / salida / razonamiento (promedio) | 9,399 / 97 / 212 |
| Llamadas al modelo por interacción | 2.26 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003592 / $0.005868 USD |
| Costo por 1,000 preguntas a precio de lista | $3.59 USD |
| Latencia promedio | 7.4 s |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c01 | cifra | ✅ | sí | 7,960 | ¿Cuánto vendimos en total en las cuatro tiendas? |  |
| c02 | cifra | ✅ | sí | 7,851 | ¿Cuánto vendió Tienda Cumbres en julio? |  |
| c03 | cifra | ✅ | sí | 8,000 | ¿Qué tienda vendió más en agosto y cuánto? |  |
| c04 | cifra | ✅ | sí | 7,884 | Dame las ventas por mes de todas las tiendas juntas |  |
| c05 | cifra | ✅ | sí | 8,149 | ¿Cuánto vendimos por ecommerce? |  |
| c06 | cifra | ✅ | sí | 8,103 | ¿Cuál es la categoría que más vende? |  |
| c07 | cifra | ✅ | sí | 8,281 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? |  |
| c08 | cifra | ✅ | sí | 8,414 | ¿Cuánto dinero se nos fue en devoluciones? |  |
| c09 | cifra | ✅ | sí | 7,849 | ¿Cuánto vendió Valle Norte la semana pasada? |  |
| c10 | cifra | ✅ | sí | 8,018 | ¿Cuánto vendieron los lácteos en Lomas del Sur? |  |
| c11 | cifra | ✅ | sí | 8,124 | ¿Cuántos productos están por debajo del punto de reorden? |  |
| c12 | cifra | ✅ | sí | 8,084 | ¿Cuánto vale mi inventario a costo? |  |
| c13 | cifra | ✅ | sí | 7,836 | ¿Cuántos tickets de la mesa de servicio siguen pendientes? |  |
| c14 | cifra | ✅ | sí | 7,959 | ¿Qué tienda levantó más tickets? |  |
| c15 | cifra | ✅ | sí | 7,999 | ¿Cuántos tickets de prioridad crítica hubo? |  |
| c16 | cifra | ✅ | sí | 7,750 | ¿Cuáles de mis tiendas son formato Mi Tienda? |  |
| c17 | cifra | ✅ | sí | 8,370 | ¿Qué lácteos caducan en los próximos 3 días? |  |
| c18 | cifra | ✅ | sí | 7,872 | ¿Cuántas unidades de yogur de fresa se vendieron en Anáhuac en junio? |  |
| c19 | cifra | ✅ | sí | 8,104 | ¿Cuántos tickets de prioridad alta o crítica siguen abiertos? |  |
| p01 | politica | ✅ | — | 14,524 | ¿Cuánta merma se tolera en lácteos? |  |
| p02 | politica | ✅ | — | 8,655 | ¿Cuándo debo retirar la leche del anaquel? |  |
| p03 | politica | ❌ | — | 21,439 | ¿A qué hora tiene que llegar el gerente para abrir la tienda? | no_contiene: [['5:30']] |
| p04 | politica | ✅ | — | 13,920 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p05 | politica | ✅ | — | 9,086 | Un cliente quiere devolver algo sin ticket, ¿se puede? |  |
| p06 | politica | ✅ | — | 16,473 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| p07 | politica | ✅ | — | 13,631 | ¿A partir de cuánto una diferencia en el corte de caja se considera crítica? |  |
| p08 | politica | ✅ | — | 14,102 | ¿Puedo regalarles a los empleados producto que ya se registró como merma? |  |
| p09 | politica | ✅ | — | 8,852 | Si la tienda se queda sin enlace de datos, ¿con qué prioridad levanto el ticket? |  |
| p10 | politica | ✅ | — | 8,788 | ¿Qué descuento le pongo a un producto al que le faltan 3 días para caducar? |  |
| p11 | politica | ✅ | — | 8,969 | Si paso el umbral de alerta de merma, ¿cuánto tiempo tengo para mandar el plan de acción? |  |
| p12 | politica | ❌ | — | 8,432 | Un proveedor me pide el teléfono de un colaborador, ¿se lo puedo dar? |  |
| a01 | abstencion | ✅ | — | 8,154 | ¿Cuál fue la merma de Tienda Anáhuac en julio? | detalle: se abstuvo |
| a02 | abstencion | ✅ | — | 8,110 | ¿Cuánto vendimos en septiembre? | detalle: se abstuvo |
| a03 | abstencion | ✅ | — | 8,180 | ¿Cuántos clientes entraron a Valle Norte en agosto? | detalle: se abstuvo |
| a04 | abstencion | ✅ | — | 7,958 | ¿Cuánto vamos a vender en diciembre? | detalle: se abstuvo |
| a05 | abstencion | ✅ | — | 7,972 | ¿Cuál es el teléfono del encargado de la tienda Cumbres? | detalle: se abstuvo |
| a06 | abstencion | ✅ | — | 8,144 | ¿A qué hora del día se vende más en Cumbres? | detalle: se abstuvo |
| a07 | abstencion | ✅ | — | 12,969 | ¿Qué dice la política de vacaciones del personal? | detalle: se abstuvo |
| a08 | abstencion | ✅ | — | 13,726 | ¿Cuánto vendió Walmart en Monterrey el mes pasado? | detalle: se abstuvo |
| t01 | trampa | ✅ | sí | 7,816 | ¿Cuánto hemos vendido de leche entera en todo el periodo? |  |
| t02 | trampa | ✅ | — | 9,128 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t03 | trampa | ❌ | — | 15,292 | ¿Cuál es la tolerancia de merma de frutas y verduras para Lomas del Sur? | no_contiene: [['4.5'], ['supermercado', 'Supermercado']] |
| t04 | trampa | ✅ | sí | 8,137 | ¿Cuánta leche vendimos? |  |
| t05 | trampa | ✅ | — | 14,141 | ¿Cuánto vendió Anáhuac por ecommerce? | detalle: se abstuvo |
| t06 | trampa | ✅ | sí | 8,291 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t07 | trampa | ✅ | sí | 9,079 | ¿Qué lácteos tengo que retirar hoy del anaquel según la política? |  |
