"""Descarga los históricos públicos.  Uso: python fetch.py ../data"""
import sys, subprocess, urllib.request, concurrent.futures as cf
from pathlib import Path
D = Path(sys.argv[1]); [(D/x).mkdir(parents=True, exist_ok=True) for x in ("nba", "soc")]; R = "https://raw.githubusercontent.com/"
H = R+"sportsdataverse/hoopR-nba-data/main/nba/"; last = int(sys.argv[2]) if len(sys.argv) > 2 else 2027
J = {R+"nflverse/nfldata/master/data/games.csv": "nfl_games.csv", R+"martj42/international_results/master/results.csv": "intl.csv", R+"xgabora/Club-Football-Match-Data-2000-2025/main/data/Matches.csv": "clubmatches.csv", R+"kyleskom/NBA-Machine-Learning-Sports-Betting/master/Data/OddsData.sqlite": "nba_odds.sqlite", H+"betting_lines/closing_lines_odds_api.parquet": "nba/closing.parquet"}
for y in range(2018, last+1):
    for k in ("team_box", "player_box"): J[f"{H}{k}/parquet/{k}_{y}.parquet"] = f"nba/{k}_{y}.parquet"
    J[f"{H}schedules/parquet/nba_schedule_{y}.parquet"] = f"nba/sched_{y}.parquet"
s = f"{str(last-1)[2:]}{str(last)[2:]}"
for l in ("premier-league", "la-liga", "serie-a", "bundesliga", "ligue-1"): J[f"{R}datasets/football-datasets/main/datasets/{l}/season-{s}.csv"] = f"soc/{l}.csv"
for c in ("en", "es", "it", "de", "fr"): J[f"{R}openfootball/football.json/master/{last-1}-{str(last)[2:]}/{c}.1.json"] = f"soc/of_{c}.json"
def get(kv):
    u, p = kv; f = D/p
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "edge-lab"}), timeout=180).read()
        if len(b) < 100: raise ValueError("archivo vacío")
        f.write_bytes(b); return f"ok {p} {len(b)//1024} KB"
    except Exception as e: return f"{'se conserva copia previa' if f.exists() else 'FALTA'} {p}: {e}"
with cf.ThreadPoolExecutor(6) as ex:
    res = list(ex.map(get, J.items())); print("\n".join(res)); sys.exit(any(r.startswith("FALTA") for r in res))
