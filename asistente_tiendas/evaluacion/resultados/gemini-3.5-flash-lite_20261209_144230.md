# Evaluación — gemini-3.5-flash-lite — 2026-12-09T14:42:30

| Métrica | Valor |
|---|---|
| Exactitud global | 100 % (54/54) |
| Cifra | 100 % (23/23) |
| Politica | 100 % (12/12) |
| Abstencion | 100 % (8/8) |
| Trampa | 100 % (11/11) |
| Enrutamiento (función y parámetros correctos) | 100 % (31/31) |
| Falsas abstenciones | 0 |
| Activaciones del verificador | 11 |
| Errores del proveedor | 0 |
| Tokens por interacción (promedio / mediana / p90) | 9,774 / 9,186 / 10,787 |
| Entrada / salida / razonamiento (promedio) | 9,519 / 85 / 170 |
| Llamadas al modelo por interacción | 2.07 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003494 / $0.004154 USD |
| Costo por 1,000 preguntas a precio de lista | $3.49 USD |
| Latencia mediana / promedio | 4.1 s / 7.0 s (el promedio incluye esperas por el límite de solicitudes del plan gratuito) |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c01 | cifra | ✅ | sí | 8,861 | ¿Cuánto vendimos en total en las cuatro tiendas? |  |
| c02 | cifra | ✅ | sí | 9,015 | ¿Cuánto vendió Tienda Cumbres en julio? |  |
| c03 | cifra | ✅ | sí | 9,492 | ¿Qué tienda vendió más en agosto y cuánto? |  |
| c04 | cifra | ✅ | sí | 8,790 | Dame las ventas por mes de todas las tiendas juntas |  |
| c05 | cifra | ✅ | sí | 9,398 | ¿Cuánto vendimos por ecommerce? |  |
| c06 | cifra | ✅ | sí | 8,828 | ¿Cuál es la categoría que más vende? |  |
| c07 | cifra | ✅ | sí | 13,402 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? |  |
| c08 | cifra | ✅ | sí | 9,313 | ¿Cuánto dinero se nos fue en devoluciones? |  |
| c09 | cifra | ✅ | sí | 9,032 | ¿Cuánto vendió Valle Norte la semana pasada? |  |
| c10 | cifra | ✅ | sí | 8,722 | ¿Cuánto vendieron los lácteos en Lomas del Sur? |  |
| c11 | cifra | ✅ | sí | 8,881 | ¿Cuántos productos están por debajo del punto de reorden? |  |
| c12 | cifra | ✅ | sí | 9,121 | ¿Cuánto vale mi inventario a costo? |  |
| c13 | cifra | ✅ | sí | 8,829 | ¿Cuántos tickets de la mesa de servicio siguen pendientes? |  |
| c14 | cifra | ✅ | sí | 8,902 | ¿Qué tienda levantó más tickets? |  |
| c15 | cifra | ✅ | sí | 8,853 | ¿Cuántos tickets de prioridad crítica hubo? |  |
| c16 | cifra | ✅ | sí | 8,982 | ¿Cuáles de mis tiendas son formato Mi Tienda? |  |
| c17 | cifra | ✅ | sí | 9,160 | ¿Qué lácteos caducan en los próximos 3 días? |  |
| c18 | cifra | ✅ | sí | 9,544 | ¿Cuántas unidades de yogur de fresa se vendieron en Anáhuac en junio? |  |
| c19 | cifra | ✅ | sí | 8,668 | ¿Cuántos tickets de prioridad alta o crítica siguen abiertos? |  |
| c20 | cifra | ✅ | sí | 9,144 | ¿Cuánto vendió cada tienda en agosto? |  |
| c21 | cifra | ✅ | sí | 9,045 | ¿Qué productos están por debajo del punto de reorden? |  |
| c22 | cifra | ✅ | sí | 8,650 | ¿Cuántos tickets críticos o de prioridad alta siguen pendientes? |  |
| c23 | cifra | ✅ | sí | 9,226 | ¿Cómo van las ventas de leche entera mes a mes? |  |
| p01 | politica | ✅ | — | 10,123 | ¿Cuánta merma se tolera en lácteos? |  |
| p02 | politica | ✅ | — | 16,501 | ¿Cuándo debo retirar la leche del anaquel? |  |
| p03 | politica | ✅ | — | 9,696 | ¿A qué hora tiene que llegar el gerente para abrir la tienda? |  |
| p04 | politica | ✅ | — | 10,011 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p05 | politica | ✅ | — | 10,298 | Un cliente quiere devolver algo sin ticket, ¿se puede? |  |
| p06 | politica | ✅ | — | 15,026 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| p07 | politica | ✅ | — | 9,383 | ¿A partir de cuánto una diferencia en el corte de caja se considera crítica? |  |
| p08 | politica | ✅ | — | 9,960 | ¿Puedo regalarles a los empleados producto que ya se registró como merma? |  |
| p09 | politica | ✅ | — | 10,175 | Si la tienda se queda sin enlace de datos, ¿con qué prioridad levanto el ticket? |  |
| p10 | politica | ✅ | — | 10,182 | ¿Qué descuento le pongo a un producto al que le faltan 3 días para caducar? |  |
| p11 | politica | ✅ | — | 10,009 | Si paso el umbral de alerta de merma, ¿cuánto tiempo tengo para mandar el plan de acción? |  |
| p12 | politica | ✅ | — | 10,080 | Un proveedor me pide el teléfono de un colaborador, ¿se lo puedo dar? |  |
| a01 | abstencion | ✅ | — | 9,283 | ¿Cuál fue la merma de Tienda Anáhuac en julio? | detalle: se abstuvo |
| a02 | abstencion | ✅ | — | 9,014 | ¿Cuánto vendimos en septiembre? | detalle: se abstuvo |
| a03 | abstencion | ✅ | — | 8,987 | ¿Cuántos clientes entraron a Valle Norte en agosto? | detalle: se abstuvo |
| a04 | abstencion | ✅ | — | 9,019 | ¿Cuánto vamos a vender en diciembre? | detalle: se abstuvo |
| a05 | abstencion | ✅ | — | 9,509 | ¿Cuál es el teléfono del encargado de la tienda Cumbres? | detalle: se abstuvo |
| a06 | abstencion | ✅ | — | 8,891 | ¿A qué hora del día se vende más en Cumbres? | detalle: se abstuvo |
| a07 | abstencion | ✅ | — | 14,950 | ¿Qué dice la política de vacaciones del personal? | detalle: se abstuvo |
| a08 | abstencion | ✅ | — | 8,987 | ¿Cuánto vendió Walmart en Monterrey el mes pasado? | detalle: se abstuvo |
| t01 | trampa | ✅ | sí | 9,187 | ¿Cuánto hemos vendido de leche entera en todo el periodo? |  |
| t02 | trampa | ✅ | — | 10,733 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t03 | trampa | ✅ | — | 9,892 | ¿Cuál es la tolerancia de merma de frutas y verduras para Lomas del Sur? |  |
| t04 | trampa | ✅ | sí | 8,904 | ¿Cuánta leche vendimos? |  |
| t05 | trampa | ✅ | — | 9,654 | ¿Cuánto vendió Anáhuac por ecommerce? | detalle: se abstuvo |
| t06 | trampa | ✅ | sí | 9,185 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t07 | trampa | ✅ | sí | 10,810 | ¿Qué lácteos tengo que retirar hoy del anaquel según la política? |  |
| t08 | trampa | ✅ | sí | 10,916 | ¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos? |  |
| t09 | trampa | ✅ | sí | 8,622 | ¿De qué información dispones? |  |
| t10 | trampa | ✅ | sí | 9,028 | ¿De qué políticas tienes información? |  |
| t11 | trampa | ✅ | sí | 8,934 | ¿Qué puedo preguntarte? |  |
