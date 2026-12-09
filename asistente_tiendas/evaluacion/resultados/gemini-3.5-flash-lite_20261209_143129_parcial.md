# Evaluación — gemini-3.5-flash-lite — 2026-12-09T14:31:29

| Métrica | Valor |
|---|---|
| Exactitud global | 100 % (12/12) |
| Cifra | 100 % (6/6) |
| Politica | 100 % (3/3) |
| Abstencion | — |
| Trampa | 100 % (3/3) |
| Enrutamiento (función y parámetros correctos) | 100 % (8/8) |
| Falsas abstenciones | 0 |
| Activaciones del verificador | 1 |
| Errores del proveedor | 0 |
| Tokens por interacción (promedio / mediana / p90) | 10,125 / 9,318 / 10,754 |
| Entrada / salida / razonamiento (promedio) | 9,810 / 149 / 167 |
| Llamadas al modelo por interacción | 2.08 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003731 / $0.004430 USD |
| Costo por 1,000 preguntas a precio de lista | $3.73 USD |
| Latencia mediana / promedio | 3.9 s / 6.2 s (el promedio incluye esperas por el límite de solicitudes del plan gratuito) |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c07 | cifra | ✅ | sí | 9,049 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? |  |
| c14 | cifra | ✅ | sí | 9,340 | ¿Qué tienda levantó más tickets? |  |
| c20 | cifra | ✅ | sí | 9,063 | ¿Cuánto vendió cada tienda en agosto? |  |
| c21 | cifra | ✅ | sí | 9,017 | ¿Qué productos están por debajo del punto de reorden? |  |
| c22 | cifra | ✅ | sí | 9,005 | ¿Cuántos tickets críticos o de prioridad alta siguen pendientes? |  |
| c23 | cifra | ✅ | sí | 9,268 | ¿Cómo van las ventas de leche entera mes a mes? |  |
| p01 | politica | ✅ | — | 9,640 | ¿Cuánta merma se tolera en lácteos? |  |
| p04 | politica | ✅ | — | 9,698 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p06 | politica | ✅ | — | 17,078 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| t02 | trampa | ✅ | — | 10,236 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t06 | trampa | ✅ | sí | 9,296 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t08 | trampa | ✅ | sí | 10,812 | ¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos? |  |
