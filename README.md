# EDGE LAB SPORTS AI

Análisis cuantitativo de NBA, NFL y soccer en español, con México como configuración predeterminada.

| Carpeta | Contenido |
|---|---|
| `web/` | App completa (PWA). JavaScript sin compilación: se abre tal cual |
| `pipeline/` | Descarga de históricos, entrenamiento, validación y foto de la jornada (Python) |
| `backend/` | Servidor opcional: FastAPI, momios de varias casas, claves cifradas, IA |
| `tests/` | Pruebas del motor, de los datos y recorrido automático de la interfaz |
| `docs/` | Instalación, modelos, fuentes y costos, estado de funciones |

**Empieza por [docs/INSTALACION.md](docs/INSTALACION.md).** La ruta más sencilla es GitHub Pages: gratis, sin servidor, se actualiza cada 6 horas y se instala en el iPhone.

## Lo más importante

El modelo puro **no** le gana al mercado. En la validación perdió 6.4 % por apuesta en NFL, 2.9 % en NBA y 11.4 % en 1X2 de fútbol. Por eso la probabilidad final parte del consenso de casas sin margen y el valor se busca comparando precios. Esa búsqueda ganó 2.8 % entre 2012 y 2026, pero perdió 3.2 % desde 2024. Úsalo para entender probabilidades y precios, no como fuente de ingresos.

## Pruebas

```
node --test tests/engine.test.cjs tests/data.test.cjs
cd backend && pytest
python -m http.server 8123 -d web & python tests/crawl.py http://localhost:8123
```
