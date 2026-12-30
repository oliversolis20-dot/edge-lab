# Modelos matemáticos

Todos se validan hacia adelante: para predecir una fecha solo se usan partidos anteriores. Los hiperparámetros se eligen en un periodo previo que no se usa para reportar resultados.

**NFL.** Puntos = μ + localía + ataque_i + defensa_j, regresión ridge con decaimiento temporal (vida media de 200 días, elegida en 2006 a 2012). El margen es normal multiplicado por la frecuencia relativa de cada diferencia (3, 7, 10 y 14 pesan más). Evaluado en 2015 a 2026.

**NBA.** Eficiencia por 100 posesiones = μ + localía + back-to-back propio y rival + ataque_i + defensa_j; ritmo aparte. Vida media de 120 días. Puntos = eficiencia × ritmo / 100. Evaluado de 2022-23 a 2025-26.

**Jugadores NBA.** Minutos (media exponencial, 6 juegos) × tasa por minuto (25 juegos, encogida hacia su posición) × ajuste del rival. Distribución binomial negativa con varianza estimada de residuos. Doble-doble y triple-doble con cópula gaussiana y correlaciones medidas.

**Soccer.** log λ = μ + localía + ataque_i + defensa_j, Poisson ponderada (vida media de 330 días) con corrección Dixon-Coles para 0-0, 1-0, 0-1 y 1-1. De la matriz salen todos los mercados a 90 minutos. Córners, tarjetas y tiros: misma regresión con sobredispersión. Liga MX: fuerza derivada de la tabla del torneo anterior con encogimiento de 10 partidos. Selecciones: Elo más Poisson sobre la diferencia.

**Probabilidad final.** Regresión logística sobre logit(mercado) y logit(modelo), con pesos no negativos. En soccer el modelo recibe peso 0; en NBA, 0.004; en NFL, 0.044. Sin momios se usa el modelo puro y se marca *Experimental*. La casa evaluada se excluye de su propia referencia.

**Valor.** Implícita = 1/cuota. Sin margen = implícita / suma de implícitas de la misma casa. Justa = 1/p. Edge = p − sin margen (si falta el precio contrario se compara contra la implícita, que es más exigente). EV = p·cuota − 1; con devolución, EV = p_gana·(cuota − 1) − p_pierde. Líneas de cuarto: promedio de las dos medias apuestas.

**Parlays.** Selecciones del mismo partido se evalúan sobre los mismos marcadores simulados (Monte Carlo reproducible, hasta 100,000). Entre partidos distintos se asume independencia. Props y córners del mismo partido no tienen dependencia medida: la app lo avisa.

**Confianza (0 a 100).** Validación 30, casas de referencia 25, frescura 20, muestra 15, bajas resueltas 10. Es una rúbrica transparente de calidad de evidencia; no está calibrada contra resultados y no es la probabilidad de ganar.

**No implementado y por qué.** XGBoost, LightGBM y series temporales: con solo resultados y box scores, el margen de mejora está muy por debajo de la distancia al mercado, y añadirían complejidad sin validación. El primer paso útil sería sumar alineaciones, quarterback titular y xG.

## Resultados

Ver *Historial de rendimiento* en la app o `web/data/backtest.json`. Incluye Brier, log loss, calibración, ROI con intervalo de 95 %, drawdown y desglose por liga y temporada. El CLV se mide en tus apuestas cuando capturas el momio de cierre.
