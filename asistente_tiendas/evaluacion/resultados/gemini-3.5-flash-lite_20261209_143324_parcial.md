# Evaluación — gemini-3.5-flash-lite — 2026-12-09T14:33:24

| Métrica | Valor |
|---|---|
| Exactitud global | 100 % (12/12) |
| Cifra | 100 % (6/6) |
| Politica | 100 % (3/3) |
| Abstencion | — |
| Trampa | 100 % (3/3) |
| Enrutamiento (función y parámetros correctos) | 100 % (8/8) |
| Falsas abstenciones | 0 |
| Activaciones del verificador | 0 |
| Errores del proveedor | 0 |
| Tokens por interacción (promedio / mediana / p90) | 9,495 / 9,320 / 10,171 |
| Entrada / salida / razonamiento (promedio) | 9,278 / 92 / 124 |
| Llamadas al modelo por interacción | 2.00 |
| Costo por interacción a precio de lista (prom. / p90) | $0.003325 / $0.003794 USD |
| Costo por 1,000 preguntas a precio de lista | $3.33 USD |
| Latencia mediana / promedio | 5.2 s / 6.4 s (el promedio incluye esperas por el límite de solicitudes del plan gratuito) |

Precios de lista usados: {'entrada': 0.3, 'salida': 2.5} USD por 1M tokens (consultados 2026-12-08). En el plan gratuito el costo real fue $0.

## Detalle

| ID | Tipo | ¿Correcta? | Enrutamiento | Tokens | Pregunta | Observación |
|---|---|---|---|---|---|---|
| c07 | cifra | ✅ | sí | 9,100 | ¿Cuáles son los 5 productos que más dinero dejan en ventas? |  |
| c14 | cifra | ✅ | sí | 8,684 | ¿Qué tienda levantó más tickets? |  |
| c20 | cifra | ✅ | sí | 9,204 | ¿Cuánto vendió cada tienda en agosto? |  |
| c21 | cifra | ✅ | sí | 8,950 | ¿Qué productos están por debajo del punto de reorden? |  |
| c22 | cifra | ✅ | sí | 8,655 | ¿Cuántos tickets críticos o de prioridad alta siguen pendientes? |  |
| c23 | cifra | ✅ | sí | 9,230 | ¿Cómo van las ventas de leche entera mes a mes? |  |
| p01 | politica | ✅ | — | 9,917 | ¿Cuánta merma se tolera en lácteos? |  |
| p04 | politica | ✅ | — | 10,150 | ¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente? |  |
| p06 | politica | ✅ | — | 10,006 | ¿Qué hago si se va la luz y los refrigeradores dejan de funcionar? |  |
| t02 | trampa | ✅ | — | 10,173 | ¿Cuánto tiempo tiene un cliente para devolver una licuadora? |  |
| t06 | trampa | ✅ | sí | 9,411 | Compara las ventas de junio contra agosto en Valle Norte |  |
| t08 | trampa | ✅ | sí | 10,461 | ¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos? |  |
