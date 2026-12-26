# Protocolo, escrito antes de ver la prueba final

- **Pregunta:** ¿un modelo que parte del precio de Polymarket pronostica mejor que el precio solo?
- **Muestra:** mercados Sí/No cerrados, 20 eventos de mayor volumen por etiqueta y mes, máximo 3 mercados por evento.
- **Momento:** 30, 14 y 7 días antes del cierre programado, con precio entre 5 % y 95 %.
- **Tramos por fecha:** entrena con lo cerrado antes del 2026-04-01; elige modelo con abril-julio de 2026; la prueba va desde el 2026-08-01 y se mira una vez.
- **Medida principal:** Brier contra el precio del mercado, en la misma muestra. Intervalo de 95 % remuestreando eventos completos.
- **Para decir «mejor que el mercado»:** el intervalo entero debe quedar por debajo de cero. Si no, se informa «sin diferencia demostrable».
- **El mercado sin cambios también compite** al elegir modelo.
- **Nicho nuevo:** se entrena con tres nichos y se prueba en el cuarto.
- **Claude:** solo casos desde el 2026-07-01, sin ver el precio ni noticias.
