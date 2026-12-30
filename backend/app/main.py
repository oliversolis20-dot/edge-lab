import asyncio, base64, datetime as dt, hashlib, re, secrets, time
from contextlib import asynccontextmanager
from pathlib import Path
import httpx
from cryptography.fernet import Fernet
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from .config import settings
from .db import ApiKey, Base, OddsSnapshot, Prediction, Session, SourceStatus, Usage, engine
from .providers import PROVIDERS, ApiFootball, ProviderError
S = settings(); SERVICES = {"theoddsapi": "odds_api_key", "apifootball": "api_football_key", "anthropic": "anthropic_api_key"}
def fernet(): return Fernet(base64.urlsafe_b64encode(hashlib.sha256((S.secret_key or S.admin_token).encode()).digest()))
def key(service: str) -> str:
    with Session() as s: r = s.get(ApiKey, service)
    return fernet().decrypt(r.secret.encode()).decode() if r else getattr(S, SERVICES[service])
def status(src, state, detail=""):
    with Session() as s: s.merge(SourceStatus(source=src, state=state, detail=detail[:300], updated_at=dt.datetime.now(dt.timezone.utc))); s.commit()
def admin(authorization: str = Header("")):
    if not S.admin_token or not secrets.compare_digest(authorization.removeprefix("Bearer "), S.admin_token): raise HTTPException(401, "No autorizado")
async def pull_odds():
    n = 0
    for p in PROVIDERS:
        k = key(p.service)
        if not k: status(p.service, "config", "Falta la clave"); continue
        try: rows = await p.odds(k)
        except (ProviderError, httpx.HTTPError) as e: status(p.service, "error", type(e).__name__ if isinstance(e, httpx.HTTPError) else str(e)); continue
        with Session() as s:
            for r in rows:
                ek = f"{r['sport']}|{r['commence']}|{r['home']}|{r['away']}"; last = s.scalars(select(OddsSnapshot).where(OddsSnapshot.event_key==ek, OddsSnapshot.book==r["book"], OddsSnapshot.market==r["mk"], OddsSnapshot.selection==r["sel"]).order_by(OddsSnapshot.read_at.desc()).limit(1)).first()
                if last and last.price == r["od"] and last.line == r["ln"]: continue
                s.add(OddsSnapshot(event_key=ek, sport=r["sport"], home=r["home"], away=r["away"], commence=r["commence"], book=r["book"], market=r["mk"], selection=r["sel"], line=r["ln"], price=r["od"], provider=p.service)); n += 1
            s.commit()
        status(p.service, "ok", f"{len(rows)} momios leídos, {n} cambios")
    return n
async def loop():
    while True:
        try: await pull_odds()
        except Exception as e: status("jobs", "error", type(e).__name__)
        await asyncio.sleep(max(5, S.odds_minutes)*60)
@asynccontextmanager
async def life(app):
    if S.database_url.startswith("sqlite"): Base.metadata.create_all(engine)
    t = asyncio.create_task(loop()) if S.enable_jobs else None
    yield
    if t: t.cancel()
app = FastAPI(title="EDGE LAB SPORTS AI", version="1.0.0", lifespan=life)
if S.allowed_origins: app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in S.allowed_origins.split(",")], allow_methods=["GET","POST","PUT"], allow_headers=["*"])
@app.middleware("http")
async def headers(req, nxt):
    r = await nxt(req); r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"; return r
@app.get("/api/health")
def health():
    with Session() as s: s.execute(text("select 1")); src = [{"source": x.source, "state": x.state, "detail": x.detail, "at": x.updated_at} for x in s.scalars(select(SourceStatus))]
    return {"ok": True, "version": app.version, "keys": {k: bool(key(k)) for k in SERVICES}, "sources": src}
class KeyIn(BaseModel): service: str; key: str = Field(min_length=8, max_length=300)
@app.put("/api/keys", dependencies=[Depends(admin)])
def put_key(b: KeyIn):
    if b.service not in SERVICES: raise HTTPException(422, "Servicio desconocido")
    with Session() as s: s.merge(ApiKey(service=b.service, secret=fernet().encrypt(b.key.encode()).decode())); s.commit()
    return {"keys": {k: bool(key(k)) for k in SERVICES}}
_cache: dict[str, tuple[float, dict]] = {}
@app.get("/api/espn")
async def espn(u: str = Query(max_length=160)):
    """Intermediario con caché de 20 s; solo rutas deportivas de ESPN."""
    if not re.fullmatch(r"(basketball/nba|football/nfl|soccer/[a-z0-9._]+)/(scoreboard|injuries)(\?dates=\d{8})?", u): raise HTTPException(422, "Ruta no permitida")
    if u in _cache and time.time()-_cache[u][0] < 20: return _cache[u][1]
    try:
        async with httpx.AsyncClient(timeout=12) as c: r = await c.get("https://site.api.espn.com/apis/site/v2/sports/"+u); r.raise_for_status(); j = r.json()
    except (httpx.HTTPError, ValueError): status("espn", "error", "sin respuesta"); raise HTTPException(502, "ESPN no respondió")
    if len(_cache) > 200: _cache.clear()
    _cache[u] = (time.time(), j); return j
@app.get("/api/odds")
def odds(sport: str | None = None, hours: int = Query(72, ge=1, le=720)):
    since = dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=hours); q = select(OddsSnapshot).where(OddsSnapshot.read_at >= since).order_by(OddsSnapshot.read_at)
    if sport: q = q.where(OddsSnapshot.sport == sport)
    with Session() as s: return {"rows": [{"sport": o.sport, "home": o.home, "away": o.away, "commence": o.commence, "book": o.book, "mk": o.market, "sel": o.selection, "ln": o.line, "od": o.price, "at": (o.read_at if o.read_at.tzinfo else o.read_at.replace(tzinfo=dt.timezone.utc)).isoformat()} for o in s.scalars(q.limit(20000))]}
@app.post("/api/odds/refresh", dependencies=[Depends(admin)])
async def refresh(): return {"changes": await pull_odds()}
class PredIn(BaseModel): event_key: str = Field(max_length=160); starts_at: dt.datetime; model_version: str = Field(max_length=20); payload: dict
@app.post("/api/predictions", status_code=201, dependencies=[Depends(admin)])
def predict(b: PredIn):
    st = b.starts_at if b.starts_at.tzinfo else b.starts_at.replace(tzinfo=dt.timezone.utc)
    if st <= dt.datetime.now(dt.timezone.utc): raise HTTPException(409, "El partido ya comenzó")
    with Session() as s:
        if s.scalars(select(Prediction).where(Prediction.event_key == b.event_key)).first(): raise HTTPException(409, "Ya existe y no se puede modificar")
        p = Prediction(event_key=b.event_key, starts_at=st.isoformat(), model_version=b.model_version, payload=b.payload); s.add(p); s.commit(); return {"id": p.id, "created_at": p.created_at}
@app.get("/api/predictions")
def predictions():
    with Session() as s: return [{"event_key": p.event_key, "created_at": p.created_at, "starts_at": p.starts_at, "model_version": p.model_version, "payload": p.payload} for p in s.scalars(select(Prediction).order_by(Prediction.id.desc()).limit(500))]
@app.get("/api/lineups/{fixture}")
async def lineups(fixture: int):
    k = key("apifootball")
    if not k: raise HTTPException(424, "Conecta API-Football")
    try: return await ApiFootball().lineups(k, fixture)
    except httpx.HTTPError: raise HTTPException(502, "API-Football no respondió")
class Img(BaseModel): type: str = Field(pattern=r"^image/(png|jpeg|webp|gif)$"); data: str = Field(max_length=8_000_000)
class AIIn(BaseModel): messages: list[dict] = Field(min_length=1, max_length=20); images: list[Img] = Field(default=[], max_length=4); web: bool = False
@app.post("/api/ai")
async def ai(b: AIIn, origin: str = Header(""), host: str = Header("")):
    ok = {o.strip() for o in S.allowed_origins.split(",") if o.strip()} | {f"https://{host}", f"http://{host}"}
    if origin not in ok: raise HTTPException(403, "Origen no permitido")
    k = key("anthropic")
    if not k: raise HTTPException(424, "Falta la clave de Anthropic en el servidor")
    day = dt.date.today().isoformat()
    with Session() as s:
        u = s.get(Usage, (day, "ai")) or Usage(day=day, service="ai", n=0)
        if u.n >= S.ai_daily_limit: raise HTTPException(429, "Límite diario de IA alcanzado")
        u.n += 1; s.merge(u); s.commit()
    msgs = [{"role": m["role"], "content": str(m["content"])[:60000]} for m in b.messages if m.get("role") in ("user","assistant")]
    if not msgs or msgs[-1]["role"] != "user": raise HTTPException(422, "El último mensaje debe ser del usuario")
    if b.images: msgs[-1]["content"] = [*({"type":"image","source":{"type":"base64","media_type":i.type,"data":i.data}} for i in b.images), {"type":"text","text":msgs[-1]["content"]}]
    body = {"model": S.ai_model, "max_tokens": 2500, "messages": msgs}
    if b.web: body["tools"] = [{"type":"web_search_20250305","name":"web_search","max_uses":5}]
    async with httpx.AsyncClient(timeout=120) as c: r = await c.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": k, "anthropic-version": "2023-06-01"}, json=body)
    if r.status_code != 200: raise HTTPException(502, "La IA respondió con error "+str(r.status_code))
    C = r.json()["content"]; src = {x["url"]: x.get("title") for t in C if t["type"] == "text" for x in (t.get("citations") or []) if x.get("url")}
    return {"text": "".join(t["text"] for t in C if t["type"] == "text"), "sources": [{"url": a, "title": t} for a, t in src.items()]}
W = (Path(__file__).resolve().parent.parent/S.web_dir).resolve()
if W.exists(): app.mount("/", StaticFiles(directory=W, html=True), name="web")
