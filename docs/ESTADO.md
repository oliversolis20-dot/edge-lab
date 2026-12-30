# Estado de funciones

**Funcionan:** inicio, calendario, picks, módulos NBA, NFL y soccer, ficha de partido, detector de valor, simulación, sensibilidad, analizador manual, constructor y generador de parlays, comparador con captura manual, estadísticas, jugadores NBA con y sin compañeros, lesiones, seguimiento, bankroll con límites, historial, favoritos, alertas en la app, modos Real, Simulación y DEMO, respaldo, PWA.

**Dependen de dónde abras la app:**

| Función | En Claude | GitHub Pages | Con servidor |
|---|---|---|---|
| Marcadores y momios en vivo (ESPN) | No | Sí | Sí |
| Clima | No | Sí | Sí |
| Chat, captura de pantalla, búsqueda web | Sí | No | Sí, con clave de Anthropic |
| Más casas (The Odds API) | No | No | Sí |
| Datos en varios dispositivos | Sí | Con respaldo | Con respaldo |

**Pendientes:** alineaciones oficiales en la interfaz (el servidor ya las consulta), EPA y props NFL, props de soccer, xG y métricas Opta, primera mitad y cuartos, clutch, cuotas de Champions y MLS con modelo propio, cuentas de usuario, notificaciones con la app cerrada.

**Probado en GitHub Actions el 30 de diciembre de 2026:** descarga, entrenamiento y lectura de momios, lesiones y marcadores de ESPN (402 momios en 72 lecturas).

**Aún sin probar con conexión real:** las llamadas del servidor a The Odds API, API-Football y Anthropic. Su lógica se probó con respuestas de ejemplo.
