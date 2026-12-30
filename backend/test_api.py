import os, datetime as dt
os.environ.update(DATABASE_URL="sqlite:///./test.db", ADMIN_TOKEN="t"*20, SECRET_KEY="s"*20, ENABLE_JOBS="false")
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.providers import TheOddsAPI
@pytest.fixture(scope="module")
def c():
    if os.path.exists("test.db"): os.remove("test.db")
    with TestClient(app) as x: yield x
    os.remove("test.db")
A = {"authorization": "Bearer "+"t"*20}
def test_salud_sin_claves(c): j = c.get("/api/health").json(); assert j["ok"] and not any(j["keys"].values())
def test_claves_cifradas_y_protegidas(c):
    b = {"service": "theoddsapi", "key": "clave-secreta-123"}; assert c.put("/api/keys", json=b).status_code == 401
    r = c.put("/api/keys", json=b, headers=A); assert r.json()["keys"]["theoddsapi"] and "secreta" not in r.text
    from app.db import ApiKey, Session
    with Session() as s: assert "secreta" not in s.get(ApiKey, "theoddsapi").secret
    from app.main import key; assert key("theoddsapi") == "clave-secreta-123"
def test_prediccion_inmutable(c):
    f = (dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=3)).isoformat(); b = {"event_key": "nba-1", "starts_at": f, "model_version": "1.0.0", "payload": {"p": [.6,.4]}}
    assert c.post("/api/predictions", json=b).status_code == 401; assert c.post("/api/predictions", json=b, headers=A).status_code == 201; assert c.post("/api/predictions", json=b, headers=A).status_code == 409
    assert c.post("/api/predictions", json={**b, "event_key": "nba-2", "starts_at": "2020-01-01T00:00:00Z"}, headers=A).status_code == 409; assert c.delete("/api/predictions").status_code == 405
def test_proxy_restringido(c):
    for u in ("https://evil.com", "../../x", "basketball/nba/scoreboard?dates=1&x=2"): assert c.get("/api/espn", params={"u": u}).status_code == 422
def test_ia_exige_origen_y_clave(c):
    m = {"messages": [{"role": "user", "content": "hola"}]}; assert c.post("/api/ai", json=m).status_code == 403; assert c.post("/api/ai", json=m, headers={"origin": "http://testserver"}).status_code == 424
def test_normaliza_the_odds_api():
    e = [{"home_team":"Boston Celtics","away_team":"Chicago Bulls","commence_time":"2026-12-31T01:00:00Z","bookmakers":[{"title":"Pinnacle","last_update":"x","markets":[{"key":"h2h","outcomes":[{"name":"Boston Celtics","price":1.2},{"name":"Chicago Bulls","price":4.9}]},{"key":"spreads","outcomes":[{"name":"Boston Celtics","price":1.95,"point":-11.5}]},{"key":"totals","outcomes":[{"name":"Over","price":1.9,"point":226.5}]}]}]}]
    r = TheOddsAPI.parse(e, "nba"); assert [(x["mk"],x["sel"],x["ln"]) for x in r] == [("ml","h",None),("ml","a",None),("sp","h",-11.5),("tot","o",226.5)]
def test_sirve_la_app(c): assert "EDGE LAB" in c.get("/").text and c.get("/data/backtest.json").json()["nfl"]["n"] > 1000
