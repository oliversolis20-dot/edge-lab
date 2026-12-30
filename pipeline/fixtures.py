"""Calendario europeo (openfootball) traducido a los nombres que usa el modelo (football-data.co.uk)."""
import json, re, sys, unicodedata, difflib
from pathlib import Path
from zoneinfo import ZoneInfo
import datetime as dt
AL = {"Manchester United FC":"Man United","Manchester City FC":"Man City","Nottingham Forest FC":"Nott'm Forest","Wolverhampton Wanderers FC":"Wolves","Tottenham Hotspur FC":"Tottenham","Newcastle United FC":"Newcastle","Brighton & Hove Albion FC":"Brighton","West Ham United FC":"West Ham","Leeds United FC":"Leeds","Club Atlético de Madrid":"Ath Madrid","Athletic Club":"Ath Bilbao","Real Betis Balompié":"Betis","Rayo Vallecano de Madrid":"Vallecano","RCD Espanyol de Barcelona":"Espanol","Real Sociedad de Fútbol":"Sociedad","RC Celta de Vigo":"Celta","Deportivo Alavés":"Alaves","RC Deportivo La Coruña":"La Coruna","Real Racing Club de Santander":"Santander","FC Internazionale Milano":"Inter","AC Milan":"Milan","AS Roma":"Roma","Hellas Verona FC":"Verona","Borussia Dortmund":"Dortmund","Borussia Mönchengladbach":"M'gladbach","Bayer 04 Leverkusen":"Leverkusen","FC Bayern München":"Bayern Munich","Eintracht Frankfurt":"Ein Frankfurt","1. FC Köln":"FC Koln","TSG 1899 Hoffenheim":"Hoffenheim","1. FSV Mainz 05":"Mainz","SV Werder Bremen":"Werder Bremen","Hamburger SV":"Hamburg","1. FC Union Berlin":"Union Berlin","FC St. Pauli 1910":"St Pauli","VfB Stuttgart":"Stuttgart","Paris Saint-Germain FC":"Paris SG","Olympique de Marseille":"Marseille","Olympique Lyonnais":"Lyon","AS Monaco FC":"Monaco","Stade Rennais FC 1901":"Rennes","Stade Brestois 29":"Brest","AS Saint-Étienne":"St Etienne","RC Strasbourg Alsace":"Strasbourg","Racing Club de Lens":"Lens","Lille OSC":"Lille","FC Schalke 04":"Schalke 04"}
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode().lower(); s = re.sub(r"\b(fc|cf|afc|ac|as|ssc|us|ud|cd|rcd|sc|sv|calcio|1907|1909|1913|1919|1846|club|de|the|real|bc|05|04|1899|1904|1910|cfc|acf|aj|hac|ogc|ss|sd|1900|1927|losc)\b"," ",s); return re.sub(r"[^a-z ]","",s).strip()
def ft(m):
    s = m.get("score"); f = s.get("ft") if isinstance(s, dict) else s
    return (list(f) if f else [None, None])[:2]
def main(datadir, out):
    S = json.load(open(f"{out}/soccer.json")); lg = {"E0":("en","Europe/London"),"SP1":("es","Europe/Madrid"),"I1":("it","Europe/Rome"),"D1":("de","Europe/Berlin"),"F1":("fr","Europe/Paris")}; res = {}
    for d,(c,tz) in lg.items():
        J = json.load(open(f"{datadir}/soc/of_{c}.json"))["matches"]; T = list(S["leagues"][d]["teams"]); names = {m["team1"] for m in J}|{m["team2"] for m in J}; mp = {}
        for n in names:
            if n in AL and AL[n] in T: mp[n]=AL[n]; continue
            m = difflib.get_close_matches(norm(n), [norm(t) for t in T], 1, .55); mp[n] = next((t for t in T if norm(t)==m[0]), None) if m else None
        bad = {k:v for k,v in mp.items() if v is None}; dup = len(set(mp.values()))!=len(mp); print(d, len(names), "sin mapear:", bad, "duplicados:" , dup)
        if bad or dup: print(sorted(mp.items(), key=lambda x: str(x[1])), sorted(set(T)-set(mp.values())))
        rows = []
        for m in J:
            t = m.get("time") or "15:00"; u = dt.datetime.fromisoformat(f"{m['date']}T{t[:5]}").replace(tzinfo=ZoneInfo(tz)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
            rows.append([u, mp[m["team1"]], mp[m["team2"]], int(re.sub(r"\D","",m["round"]) or 0), *ft(m), 1 if m.get("time") else 0])
        res[d] = rows
    Path(f"{out}/fixtures.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",",":")), encoding="utf-8")
if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
