"""Proveedores intercambiables. Para añadir uno: hereda de OddsProvider, devuelve filas normalizadas y regístralo en PROVIDERS."""
import datetime as dt
from abc import ABC, abstractmethod
import httpx
class ProviderError(Exception): pass
class OddsProvider(ABC):
    name: str; service: str
    @abstractmethod
    async def odds(self, key: str) -> list[dict]:
        """Filas {sport, home, away, commence, book, mk, sel, ln, od, at}."""
class TheOddsAPI(OddsProvider):
    name, service = "The Odds API", "theoddsapi"
    SPORTS = {"basketball_nba":"nba","americanfootball_nfl":"nfl","soccer_epl":"soccer","soccer_mexico_ligamx":"soccer","soccer_spain_la_liga":"soccer"}
    async def odds(self, key):
        out = []
        async with httpx.AsyncClient(timeout=25) as c:
            for s, sp in self.SPORTS.items():
                r = await c.get(f"https://api.the-odds-api.com/v4/sports/{s}/odds", params={"apiKey": key, "regions": "eu", "markets": "h2h,spreads,totals" if sp != "soccer" else "h2h,totals", "oddsFormat": "decimal"})
                if r.status_code == 401: raise ProviderError("clave rechazada")
                if r.status_code == 429: raise ProviderError("cuota agotada")
                if r.status_code == 404: continue
                r.raise_for_status(); out += self.parse(r.json(), sp)
        return out
    @staticmethod
    def parse(events, sport):
        rows = []
        for e in events:
            for b in e.get("bookmakers", []):
                for m in b["markets"]:
                    mk = {"h2h": "1x2" if sport == "soccer" else "ml", "spreads": "sp", "totals": "tot"}.get(m["key"])
                    if not mk: continue
                    for o in m["outcomes"]:
                        sel = {"Over":"o","Under":"u","Draw":"d", e["home_team"]:"h", e["away_team"]:"a"}.get(o["name"])
                        if sel and o["price"] > 1: rows.append({"sport": sport, "home": e["home_team"], "away": e["away_team"], "commence": e["commence_time"], "book": b["title"], "mk": mk, "sel": sel, "ln": o.get("point"), "od": float(o["price"]), "at": m.get("last_update") or b.get("last_update")})
        return rows
class ApiFootball:
    name, service = "API-Football", "apifootball"
    async def lineups(self, key: str, fixture: int):
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get("https://v3.football.api-sports.io/fixtures/lineups", params={"fixture": fixture}, headers={"x-apisports-key": key}); r.raise_for_status(); return r.json().get("response", [])
    async def injuries(self, key: str, date: dt.date):
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get("https://v3.football.api-sports.io/injuries", params={"date": date.isoformat()}, headers={"x-apisports-key": key}); r.raise_for_status(); return r.json().get("response", [])
PROVIDERS: list[OddsProvider] = [TheOddsAPI()]
