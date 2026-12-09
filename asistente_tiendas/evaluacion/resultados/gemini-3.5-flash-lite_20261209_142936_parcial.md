# Evaluación — gemini-3.5-flash-lite — 2026-12-09T14:29:36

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
| Tokens por interacción (promedio / mediana / p90) | 10,357 / 9,438 / 13,137 |
| Entrada / salida / razonamiento (promedio) | 10,077 / 119 / 160 |
| Llamadas al modelo por interacción | 2.17 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003722 / $0.004315 USD |
| Costo por 1,000 preguntas a precio de lista | $3.72 USD |
| Latencia mediana / promedio | 3.5 s / 5.7 s (el promedio incluye esperas por el límite de solicitudes del plan gratuito) |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c07 | cifra | ✅ | sí | 13,403 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? |  |
| c14 | cifra | ✅ | sí | 9,226 | ¿Qué tienda levantó más tickets? |  |
| c20 | cifra | ✅ | sí | 8,850 | ¿Cuánto vendió cada tienda en agosto? |  |
| c21 | cifra | ✅ | sí | 8,883 | ¿Qué productos están por debajo del punto de reorden? |  |
| c22 | cifra | ✅ | sí | 8,651 | ¿Cuántos tickets críticos o de prioridad alta siguen pendientes? |  |
| c23 | cifra | ✅ | sí | 9,028 | ¿Cómo van las ventas de leche entera mes a mes? |  |
| p01 | politica | ✅ | — | 9,649 | ¿Cuánta merma se tolera en lácteos? |  |
| p04 | politica | ✅ | — | 10,006 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p06 | politica | ✅ | — | 16,186 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| t02 | trampa | ✅ | — | 10,463 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t06 | trampa | ✅ | sí | 9,193 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t08 | trampa | ✅ | sí | 10,746 | ¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos? |  |
