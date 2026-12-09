"""Preguntas de ejemplo: los botones de la app y la respuesta a «¿qué puedo preguntarte?».

Solo preguntas con respuesta. Cada una debe estar en evaluacion/preguntas.json (lo exige
tests/test_evaluacion.py), así cada corrida de la evaluación comprueba que el modelo las responde bien.
"""

EJEMPLOS = [
    "¿Cuánto vendió cada tienda en agosto?",
    "¿Cuánto tiempo tiene un cliente para devolver una licuadora?",
    "¿Qué productos están por debajo del punto de reorden?",
    "¿Cuántos tickets críticos o de prioridad alta siguen pendientes?",
    "¿Cómo van las ventas de leche entera mes a mes?",
    "¿Qué hago si se va la luz y los refrigeradores dejan de funcionar?",
    "¿Qué lácteos caducan en los próximos 3 días y cuándo debo retirarlos?",
    "¿Qué tienda levantó más tickets?",
    "¿Cuáles son los 5 productos que más dinero dejan en ventas?",
    "¿Cuánta merma se tolera en lácteos?",
    "Compara las ventas de junio contra agosto en Valle Norte",
    "¿Hasta qué monto puede autorizar una devolución el supervisor de servicio al cliente?",
]
