"""Entrena todo y escribe web/data/*.json.  Uso: python run.py --data ../data --out ../web/data [--only nfl|nba|soccer]"""
import argparse, datetime, json, sys, time
from pathlib import Path
from edgelab import nfl, nba, nba_players, soccer
from edgelab.common import dump
ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--out", required=True); ap.add_argument("--only"); a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True); bf = out/"backtest.json"; bt = json.loads(bf.read_text()) if bf.exists() else {}
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"); VER = "1.0.0"
def step(n): return a.only in (None, n)
if step("nfl"):
    t = time.time(); bt["nfl"] = nfl.run(f"{a.data}/nfl_games.csv", a.out); print("nfl", round(time.time()-t), "s")
if step("nba"):
    t = time.time(); d, v, (T, teams, *_r) = nba.run(f"{a.data}/nba", f"{a.data}/nba_odds.sqlite", f"{a.data}/nba/closing.parquet", a.out); dump(out/"nba.json", d); bt["nba"] = v
    p, log, pv = nba_players.run(f"{a.data}/nba", T, teams); dump(out/"nba_players.json", p); dump(out/"nba_log.json", log); bt["nba_props"] = pv; print("nba", round(time.time()-t), "s", len(p["players"]), "jugadores")
if step("soccer"):
    t = time.time(); d, v = soccer.run(a.data); n, nv = soccer.national(a.data); d["national"] = n; v["selecciones"] = nv; dump(out/"soccer.json", d); bt["soccer"] = v; print("soccer", round(time.time()-t), "s")
bt["version"] = VER; bt["trained"] = now; dump(bf, bt)
