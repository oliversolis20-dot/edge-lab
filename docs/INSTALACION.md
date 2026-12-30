# Instalación

## Opción A. GitHub Pages (recomendada, gratis)

1. Crea un repositorio público nuevo en GitHub, por ejemplo `edge-lab`.
2. Sube **todo** el contenido de este zip, incluida la carpeta oculta `.github`.
3. En *Settings > Pages*, en *Source* elige **GitHub Actions**.
4. En *Actions*, abre **Actualizar datos y publicar** y toca *Run workflow*. Tarda unos 6 minutos.
5. Abre `https://TU-USUARIO.github.io/edge-lab/` en Safari, toca Compartir y **Agregar a inicio**.

Cada 6 horas descarga resultados, reentrena, vuelve a validar y publica. Con la app abierta, marcadores y momios de ESPN se leen directo desde tu teléfono: cada 30 segundos si hay juegos en curso y cada 5 minutos si no.

GitHub pausa las tareas programadas tras 60 días sin actividad en el repositorio; se reactivan con un clic.

## Opción B. Con servidor (más casas, IA fuera de Claude)

```
cp .env.example backend/.env        # llena ADMIN_TOKEN y SECRET_KEY
docker compose up --build           # http://localhost:8000
```

Sin Docker: `pip install -r backend/requirements.txt && cd backend && uvicorn app.main:app`.

**Render**: *New > Blueprint*, elige tu repositorio (usa `render.yaml`) y pega la URL de tu base. **Supabase**: crea un proyecto, ejecuta `backend/migrations/001_inicial.sql` en *SQL Editor* y copia la cadena de conexión en `DATABASE_URL`.

Si la interfaz está en GitHub Pages y el servidor en Render, pon `ALLOWED_ORIGINS=https://TU-USUARIO.github.io` y escribe la dirección del servidor en *Configuración > Tu servidor*.

## Conectar APIs

En *Configuración > Tu servidor y claves*: elige el servicio, pega la clave y tu `ADMIN_TOKEN`. Se cifra en el servidor y nunca regresa al navegador.

| Servicio | Dónde se obtiene | Qué activa |
|---|---|---|
| The Odds API | the-odds-api.com | Pinnacle, Betfair y otras casas europeas |
| API-Football | dashboard.api-football.com | Alineaciones y bajas de soccer (ruta `/api/lineups`) |
| Anthropic | platform.claude.com | Chat, lectura de capturas y búsqueda web fuera de Claude |

El servidor es para uso personal: no tiene cuentas de usuario. Si lo abres a más personas, agrega autenticación de Supabase antes.

## Entrenar a mano

```
cd pipeline && pip install -r requirements.txt
python fetch.py ../data && python run.py --data ../data --out ../web/data
python fixtures.py ../data ../web/data && python live_snapshot.py ../web/data
```

Al iniciar la temporada 2027-28 cambia `last` en `fetch.py`, `nba.py`, `nba_players.py` y `soccer.py`.
