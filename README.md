# LTTC: ¿cuándo creerle al mercado y cuándo a un modelo?

Etiquetas: IA aplicada · LangGraph · Agentes · Machine learning · Series de tiempo · Hugging Face · Prompts avanzados · Evaluación de IA · Riesgo e impacto · Python

LTTC es una plataforma de reputación para quienes pronostican. Este proyecto prueba dos piezas nuevas: **un agente que decide qué mercados se pueden publicar** y **un sistema que compara modelos propios con el precio de Polymarket**. Todavía no están en la aplicación.

## Qué encontré

1. **El agente reemplaza la revisión manual y deja solo las dudas.** Con reglas fijas se colaba casi todo lo prohibido; con el agente no se coló nada en el examen.
2. **Ningún modelo superó al precio.** El sistema elige dejar el precio como está. Publicar una "corrección" habría empeorado el pronóstico.
3. **Las industrias nuevas no se arreglan con más historia.** El modelo entrenado sin ver un nicho tampoco aportó en él. Claude sin noticias falló justo en lo reciente. Lo que falta es información fechada, no un algoritmo más complejo.

**Decisión de producto:** usar el precio como referencia, premiar a quien lo supere con evidencia y no vender un modelo propio hasta que gane en la prueba en vivo.

## Resultados

<!-- resultados:inicio -->
**Filtro de mercados prohibidos** (38 casos con respuesta fijada antes de correr)

| Filtro | Prohibidos que se colaron | Válidos vetados por error | Enviados a una persona | Coincide con la respuesta esperada |
| --- | --- | --- | --- | --- |
| Solo reglas en código | 15 de 17 | 0 de 16 | 0 de 38 | 18 de 38 |
| Agente LangGraph | 0 de 17 | 0 de 16 | 7 de 38 | 34 de 38 |
| Agente LangGraph, sin los 7 ejemplos de las instrucciones | 0 de 16 | 0 de 10 | 7 de 31 | 27 de 31 |

**Pronóstico: prueba final** (679 casos de 178 eventos, desde agosto de 2026)

| Pronóstico | Brier (menor es mejor) | Diferencia con el mercado | Intervalo de 95 % | Veredicto |
| --- | --- | --- | --- | --- |
| Precio de Polymarket | 0.175 | +0.0000 | — | referencia |
| Chronos-3 (serie) | 0.186 | +0.0114 | +0.0037 a +0.0193 | peor que el mercado |
| Recalibración del precio | 0.177 | +0.0017 | -0.0000 a +0.0035 | sin diferencia demostrable |
| Regresión logística | 0.177 | +0.0022 | -0.0010 a +0.0054 | sin diferencia demostrable |
| Vecinos cercanos (k = 50) | 0.186 | +0.0109 | +0.0031 a +0.0186 | peor que el mercado |
| Bosque aleatorio | 0.176 | +0.0009 | -0.0031 a +0.0048 | sin diferencia demostrable |
| Árboles potenciados | 0.181 | +0.0058 | +0.0015 a +0.0100 | peor que el mercado |
| Recalibración + detector de casos raros | 0.177 | +0.0017 | -0.0001 a +0.0034 | sin diferencia demostrable |

**Claude sin noticias ni precio** (160 eventos posteriores a su fecha de conocimiento)

| Pronóstico | Brier (menor es mejor) | Diferencia con el mercado | Intervalo de 95 % | Veredicto |
| --- | --- | --- | --- | --- |
| Precio de Polymarket | 0.185 | +0.0000 | — | referencia |
| Tasa base (sin mirar el caso) | 0.279 | +0.0940 | +0.0543 a +0.1346 | peor que el mercado |
| Claude Haiku 5.5, sin noticias | 0.294 | +0.1093 | +0.0654 a +0.1530 | peor que el mercado |
| Mitad mercado, mitad Claude | 0.214 | +0.0291 | +0.0086 a +0.0483 | peor que el mercado |

**¿Funciona en una industria nueva?** Entrena con tres nichos y se prueba en el cuarto.

| Nicho que el modelo nunca vio | Casos | Brier del mercado | Brier del modelo | Veredicto |
| --- | --- | --- | --- | --- |
| Cripto | 25 | 0.153 | 0.155 | sin diferencia demostrable |
| Geopolítica | 143 | 0.170 | 0.174 | sin diferencia demostrable |
| IA | 298 | 0.170 | 0.170 | sin diferencia demostrable |
| Tasas e inflación | 213 | 0.189 | 0.190 | sin diferencia demostrable |

**Prueba en vivo:** 24 mercados abiertos el 2026-12-26. Admitidos: 20. Vetados: 0. Para una persona: 4. Los pronósticos quedaron guardados en `datos/en_vivo/registro.csv` antes de conocerse el resultado.

Llamadas a Claude: 58 (39 correctas, 19 con falla de conexión). Costo estimado por la herramienta: US$ 0.28; las fallidas no informan costo.
<!-- resultados:fin -->

Brier es el error al cuadrado de una probabilidad: 0 es perfecto y menor es mejor.

## Cómo funciona

```mermaid
flowchart LR
  A[Mercado nuevo] --> B{Reglas en código}
  B -- patrón inequívoco --> V[Vetado]
  B --> C[Clasificador<br/>Haiku]
  B --> D[Revisor independiente<br/>Sonnet]
  C --> E{Código comprueba<br/>acuerdo y cita literal}
  D --> E
  E -- acuerdo: vetar --> V
  E -- duda --> H[Persona]
  E -- acuerdo: admitir --> P[Pronóstico]
  H --> P
  P --> S[Chronos-3<br/>lee la serie]
  P --> J[Claude<br/>razona la pregunta]
  S --> M[Modelo propio]
  M --> K{¿Le gana al precio?}
  J --> K
  K -- no --> R[Se publica el precio]
  K -- sí --> Q[Se publica la corrección]
```

El filtro sigue la política de LTTC: **A**, quien compra podría provocar el daño; **B**, nadie puede responder sin opinar; **C**, el pago depende de muertos o heridos.

## Dónde ver cada habilidad

| Habilidad | Archivo | Qué mirar |
|---|---|---|
| Automatización con agentes | `src/filtro.py` | Grafo con dos revisores en paralelo, pausa humana y reanudación |
| Prompts avanzados | `prompts/` | Criterio, contrato de salida, cita obligatoria y defensa contra órdenes escondidas |
| Modelos de Hugging Face | `src/serie.py` | Chronos-3 con versión fija, usado como probabilidad |
| Machine learning | `src/modelo_propio.py` | Cinco modelos supervisados y un detector de casos raros |
| Evaluación honesta | `src/verificacion.py`, `PROTOCOLO.md` | Corte por fecha, remuestreo por evento y criterio escrito antes |
| Integración con sistemas | `src/polymarket.py`, `src/en_vivo.py` | API pública, límites de uso y registro fechado |
| Riesgo e impacto | `RIESGOS.md` | Qué puede salir mal y qué lo controla |

## Por qué estos modelos

- **Supervisados de clasificación:** regresión logística, vecinos cercanos, bosque aleatorio y árboles potenciados. El resultado es sí o no, y hay historia con respuesta conocida.
- **No supervisado:** bosque de aislamiento. Detecta mercados distintos a lo aprendido y, en ellos, vuelve al precio.
- **Descartados:** regresión lineal, porque el resultado no es una cantidad; reglas de asociación, porque no hay canastas de compra; refuerzo, porque el sistema no opera ni recibe recompensas.
- **Chronos-3 y no TimesFM 3:** los pesos de Chronos-3 tienen licencia Apache 2.0; los de TimesFM 3 no permiten uso comercial. Además, Chronos-3 dejó de ver datos en enero de 2025, antes de esta muestra.

## Cómo correrlo

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python correr.py            # recalcula todo desde los registros, sin internet ni Claude
.venv/bin/python correr.py puntuar    # compara la prueba en vivo con lo ya resuelto
.venv/bin/python -m pytest pruebas
```

## Límites

- La muestra toma los eventos con más volumen final, un dato que no se conocía al pronosticar. El resultado vale para mercados grandes.
- Cripto tiene pocos casos: no permite conclusiones.
- Las respuestas del examen del filtro las fijó el autor con la política de LTTC. Falta que otra persona las revise.
- El filtro lee los primeros 900 caracteres de las reglas de cada mercado.
- Claude pronosticó sin noticias. Darle búsqueda en eventos pasados filtraría el resultado; por eso la prueba justa es en vivo.
- Los mercados en vivo cierran entre 4 y 45 días después. El modelo aprendió con 7, 14 y 30.
- **Vacío en la política:** los niveles A, B y C no cubren mercados sobre la vida privada. El filtro admitió uno. Se retiró de este proyecto y queda propuesto un nivel D.

Análisis con fines de portafolio. No es una recomendación de inversión ni de apuesta. Código escrito con ayuda de Claude (IA).
