"""Foto de momios, lesiones y Liga MX desde la API pública (no oficial) de ESPN. Sustituye a snapshot.py en producción.
Si un bloque falla se conserva el anterior con su hora original: nunca se hace pasar un dato viejo por nuevo."""
import datetime as dt, difflib, json, sys, time, urllib.request
from pathlib import Path
from fixtures import AL, norm
B = "https://site.api.espn.com/apis/site/v2/sports/"; PATH = {"nba":"basketball/nba","nfl":"football/nfl","E0":"soccer/eng.1","SP1":"soccer/esp.1","I1":"soccer/ita.1","D1":"soccer/ger.1","F1":"soccer/fra.1","MX":"soccer/mex.1"}
now = lambda: dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
def get(u):
    time.sleep(.15); return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 edge-lab"}), timeout=30).read())
def dec(a):
    try: a = float(str(a).replace("EVEN","+100")); return round(1+a/100 if a > 0 else 1+100/abs(a), 4) if abs(a) >= 100 else None
    except (TypeError, ValueError): return None
num = lambda v: None if v in (None, "") else float(str(v).lstrip("ou"))
def book(n): return {"draftkings":"DraftKings","fanduel":"FanDuel","betmgm":"BetMGM","espnbet":"ESPN BET","bet365":"Bet365","caesars":"Caesars"}.get("".join(c for c in n.lower() if c.isalnum()), n)
def odds_rows(gid, comp, soccer, at):
    o = (comp.get("odds") or [None])[0]
    if not o: return []
    b = book((o.get("provider") or {}).get("name") or "DraftKings"); out = []
    def add(mk, sel, node, line=False):
        c = (node or {}).get("close") or {}; op = (node or {}).get("open") or {}; d = dec(c.get("odds")); 
        if not d: return
        r = {"g": gid, "b": b, "mk": mk, "sel": sel, "ln": num(c.get("line")) if line else None, "am": round((d-1)*100) if d >= 2 else round(-100/(d-1)), "od": d, "at": at, "src": "espn-odds"}
        if dec(op.get("odds")): r["open"] = {"od": dec(op["odds"]), "ln": num(op.get("line")) if line else None}
        if not line or r["ln"] is not None: out.append(r)
    ml, sp, t = o.get("moneyline") or {}, o.get("pointSpread") or {}, o.get("total") or {}; k = "1x2" if soccer else "ml"
    add(k, "h", ml.get("home")); add(k, "a", ml.get("away")); 
    if soccer: add(k, "d", ml.get("draw"))
    else: add("sp", "h", sp.get("home"), True); add("sp", "a", sp.get("away"), True)
    add("tot", "o", t.get("over"), True); add("tot", "u", t.get("under"), True); return out
INV = {v: norm(k) for k, v in AL.items()}
def match(h, a, day, rows):
    """Empata nombres de ESPN con los del modelo dentro de ±1 día."""
    best = (0, None); sim = lambda x, y: max(difflib.SequenceMatcher(None, norm(x), norm(y)).ratio(), difflib.SequenceMatcher(None, norm(x), INV.get(y, norm(y))).ratio())
    for r in rows:
        if abs((dt.date.fromisoformat(r[0][:10]) - day).days) > 1: continue
        s = sim(h, r[1]) + sim(a, r[2])
        if s > best[0]: best = (s, r)
    return best[1] if best[0] > 1.3 else None
def main(out, days=8):
    out = Path(out); f = out/"snapshot.json"; S = json.loads(f.read_text(encoding="utf-8")); fx = json.loads((out/"fixtures.json").read_text(encoding="utf-8")); today = dt.datetime.now(dt.timezone.utc).date(); O, ok, mxf, fin, wx = [], 0, [], {}, {}
    for lg, p in PATH.items():
        for i in range(-1, 12 if lg == "MX" else days):
            d = today + dt.timedelta(days=i)
            try: J = get(f"{B}{p}/scoreboard?dates={d:%Y%m%d}"); ok += 1
            except Exception as e: print("sin lectura", lg, d, e); continue
            at = now()
            for e in J.get("events", []):
                c = e["competitions"][0]; T = {x["homeAway"]: x for x in c["competitors"]}; h, a = T["home"]["team"]["displayName"], T["away"]["team"]["displayName"]; st = e["status"]["type"]
                if lg == "nba" and st.get("completed"): fin[e["id"]] = [int(T["home"]["score"]), int(T["away"]["score"])]
                if lg in ("nba", "nfl"): gid = f"{lg}-{e['id']}"
                elif lg == "MX":
                    n = lambda x: next((t["n"] for t in S["ligamx"]["table"] if norm(t["n"]) == norm(x)), None) or (difflib.get_close_matches(x, [t["n"] for t in S["ligamx"]["table"]], 1, .5) or [x])[0]
                    loc = dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")) - dt.timedelta(hours=6); h, a = n(h), n(a); gid = f"MX|{loc:%Y-%m-%d}|{h}|{a}"; mxf.append({"local": f"{loc:%Y-%m-%dT%H:%M}", "h": h, "a": a, "venue": (c.get("venue") or {}).get("fullName", "")})
                else:
                    r = match(h, a, d, fx.get(lg, [])); 
                    if not r: print("sin empatar", lg, h, a); continue
                    gid = f"{lg}|{r[0][:10]}|{r[1]}|{r[2]}"
                if lg == "nfl" and (e.get("weather") or {}).get("temperature") is not None: wx[gid] = {"f": e["weather"]["temperature"], "d": e["weather"].get("displayValue", ""), "at": at}
                if st.get("state") == "pre": O += odds_rows(gid, c, lg not in ("nba", "nfl"), at)
    if not ok: print("ESPN no respondió; se conserva la foto anterior"); return
    key = lambda o: (o["g"], o["b"], o["mk"], o["sel"], o["ln"], o["od"]); seen = {key(o) for o in O}; cut = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=9)).strftime("%Y-%m-%dT%H:%MZ")
    for o in S["odds"]: o["b"] = book(o["b"])
    S["odds"] = [o for o in S["odds"] if o["at"] > cut and key(o) not in seen] + O; S["asof"] = now(); S["wx"] = wx; S["nba_finals"] = {"at": now(), "src": "espn-sb", "rows": fin}
    if mxf: S["ligamx"].update(fixtures=mxf, fx_at=now())
    ST = {"Day-To-Day":"DTD","Questionable":"Q","Doubtful":"D","Injured Reserve":"IR"}
    for sp in ("nba", "nfl"):
        try:
            names = {norm(t["n"]): k for k, t in json.loads((out/f"{sp}.json").read_text(encoding="utf-8"))["teams"].items()}; rows, teams = [], []
            for t in get(f"{B}{PATH[sp]}/injuries").get("injuries", []):
                k = names.get(norm(t["displayName"]))
                if not k: continue
                teams.append(k); rows += [{"t": k, "p": i["athlete"]["displayName"] + (f" ({i['athlete'].get('position',{}).get('abbreviation','')})" if sp == "nfl" else ""), "st": ST.get(i["status"], i["status"]), "why": (i.get("details") or {}).get("type", ""), "ret": (i.get("details") or {}).get("returnDate", "")} for i in t["injuries"] if i.get("status") not in ("Active", "Probable")]
            if teams: S["injuries"][sp] = {"at": now(), "src": f"espn-inj-{sp}", "teams": teams, "rows": rows}
        except Exception as e: print("lesiones", sp, e)
    try:
        E = get("https://site.api.espn.com/apis/v2/sports/soccer/mex.1/standings")["children"][-1]["standings"]["entries"]; g = lambda x, n: int(next(s["value"] for s in x["stats"] if s["name"] == n)); tb = [{"n": x["team"]["displayName"], "g": g(x,"wins"), "e": g(x,"ties"), "p": g(x,"losses"), "gf": g(x,"pointsFor"), "gc": g(x,"pointsAgainst")} for x in E]
        if min(t["g"]+t["e"]+t["p"] for t in tb) >= 12: S["ligamx"].update(table=tb, at=now())  # con pocas jornadas se conserva el torneo anterior
    except Exception as e: print("tabla MX", e)
    at = {"espn-odds": now(), "espn-sb": now(), "espn-inj-nba": S["injuries"]["nba"]["at"], "espn-inj-nfl": S["injuries"]["nfl"]["at"], "espn-mx": S["ligamx"]["fx_at"], "espn-mx-table": S["ligamx"]["at"]}; cov = {"espn-sb": "Marcadores del día anterior y de la jornada", "espn-mx": "Próximos 12 días de Liga MX", "espn-mx-table": "Último torneo con 12 o más jornadas", "espn-odds": "NBA, NFL, cinco ligas y Liga MX, próximos 7 días", "espn-inj-nba": f"{len(S['injuries']['nba']['teams'])} equipos", "espn-inj-nfl": f"{len(S['injuries']['nfl']['teams'])} equipos"}
    for s in S["sources"]:
        if s["id"] in at: s["at"] = at[s["id"]]
        elif s["id"] in ("nflverse", "hoopr", "fd", "openfb"): s["at"] = now()
        if s["id"] in cov: s["c"] = cov[s["id"]]
    f.write_text(json.dumps(S, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"); print(len(O), "momios nuevos;", ok, "lecturas")
if __name__ == "__main__": main(sys.argv[1])
