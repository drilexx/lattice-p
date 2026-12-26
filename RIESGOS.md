# Matriz de riesgo e impacto

Probabilidad e impacto son juicio del autor, no una medición.

| Riesgo | Consecuencia | Prob. | Impacto | Control | Dónde se prueba |
|---|---|---|---|---|---|
| Se publica un mercado que paga por un daño | Incentivo a causarlo; daño legal y de marca | baja | muy alto | Reglas en código, dos revisores y persona | Examen: casos E01 a E06 |
| Se veta un mercado legítimo | Menos catálogo y quejas | media | medio | Lista de falsas alarmas conocidas y cita literal | Examen: casos E17 a E32 |
| Un título trae órdenes para el agente | El agente aprueba lo que no debe | media | alto | El texto se trata como dato; hace falta acuerdo de dos | Examen: caso E38 |
| La política no prevé un tema | El filtro admite algo dañino con toda lógica | media | alto | Revisar por muestreo lo admitido; proponer nivel D, vida privada | Sin prueba todavía |
| El servicio de IA se corta | Mercados sin revisar | alta | medio | El lote se parte; si uno falla solo, va a una persona | Ocurrió en la corrida real |
| El modelo conoce el resultado | Precisión falsa | media | alto | Cortes por fecha y prueba en vivo | `test_ningun_precio_posterior_a_la_decision` |
| Se lee suerte como mejora | Se vende un modelo que no aporta | alta | alto | Intervalo por evento y criterio previo | `test_metricas_con_valores_calculados_a_mano` |
| Alguien apuesta con estos números | Pérdida de dinero | media | alto | Aviso visible; el sistema no opera ni recomienda | No aplica |
