"""NBA: eficiencia ofensiva/defensiva y ritmo por ridge con decaimiento, descanso/B2B, proyección de jugadores y validación walk-forward."""
import numpy as np, pandas as pd, sqlite3, glob
from scipy.stats import norm, nbinom
from .common import *

def load(dirp, seasons):
    T = pd.concat([pd.read_parquet(f"{dirp}/team_box_{s}.parquet") for s in seasons], ignore_index=True)
    T = T[T.season_type.isin([2, 3])].copy(); T["date"] = pd.to_datetime(T.game_date)
    num = ["field_goals_attempted","field_goals_made","free_throws_attempted","free_throws_made","offensive_rebounds","defensive_rebounds","three_point_field_goals_made","three_point_field_goals_attempted","team_score","opponent_team_score","assists","points_in_paint","fast_break_points"]
    for c in num: T[c] = pd.to_numeric(T[c], errors="coerce")
    T["tov"] = pd.to_numeric(T.total_turnovers, errors="coerce").fillna(pd.to_numeric(T.turnovers, errors="coerce"))
    T = T.dropna(subset=["field_goals_attempted","team_score"]).drop_duplicates(["game_id","team_id"])
    o = T[["game_id","team_id","offensive_rebounds","defensive_rebounds","field_goals_made","field_goals_attempted","three_point_field_goals_made","three_point_field_goals_attempted","free_throws_made","free_throws_attempted","tov"]].add_prefix("o_").rename(columns={"o_game_id":"game_id"})
    T = T.merge(o, on="game_id"); T = T[T.team_id != T.o_team_id]
    ps = lambda fga, fta, orb, tov: fga + .44*fta - orb + tov
    T["poss"] = (ps(T.field_goals_attempted, T.free_throws_attempted, T.offensive_rebounds, T.tov) + ps(T.o_field_goals_attempted, T.o_free_throws_attempted, T.o_offensive_rebounds, T.o_tov)) / 2
    keep = T.groupby("team_id").team_abbreviation.transform("size") > 100
    T = T[keep & T.poss.between(70, 140)].sort_values(["date","game_id"]).reset_index(drop=True)
    T["home"] = (T.team_home_away == "home").astype(int)
    prev = T.groupby(["team_id","season"]).date.shift(1); T["rest"] = (T.date - prev).dt.days.fillna(5).clip(1, 5); T["b2b"] = (T.rest == 1).astype(int)
    T["eff"] = 100*T.team_score/T.poss
    return T

def fit(T, asof, teams, HL=60, lam=6., lamp=6.):
    d = T[(T.date < asof) & (T.date > asof - pd.Timedelta(days=420))]; n = len(teams)
    i = d.team_id.map(teams).values; j = d.opponent_team_id.map(teams).values; r = np.arange(len(d)); w = .5 ** ((asof - d.date).dt.days.values/HL)
    X = np.zeros((len(d), 4+2*n)); X[:,0]=1; X[:,1]=d.home-.5; X[:,2]=d.b2b; X[r,4+i]=1; X[r,4+n+j]=1
    X[:,3] = d.groupby("game_id").b2b.transform("sum").values - d.b2b.values
    be = ridge(X, d.eff.values, w, np.r_[1e-6,1e-6,20,20,np.full(2*n,lam)])
    h = d.home.values == 1; Z = np.zeros((h.sum(), 1+n)); Z[:,0]=1; q=np.arange(h.sum()); Z[q,1+i[h]]=1; Z[q,1+j[h]]+=1
    bp = ridge(Z, d.poss.values[h], w[h], np.r_[1e-6,np.full(n,lamp)])
    return be, bp

def predict(be, bp, n, h, a, bh, ba, neutral=0):
    H = .5*(1-neutral); pace = bp[0]+bp[1+h]+bp[1+a]
    eh = be[0]+be[1]*H+be[2]*bh+be[3]*ba+be[4+h]+be[4+n+a]; ea = be[0]-be[1]*H+be[2]*ba+be[3]*bh+be[4+a]+be[4+n+h]
    return eh, ea, pace

def games_frame(T):
    H = T[T.home == 1]; A = T[T.home == 0][["game_id","b2b","rest"]].rename(columns={"b2b":"b2b_a","rest":"rest_a"})
    return H.merge(A, on="game_id")

def walk(T, G, teams, HL, lam):
    n = len(teams); rows = []
    for dt, d in G.groupby("date"):
        be, bp = fit(T, dt, teams, HL, lam); h = d.team_id.map(teams).values; a = d.opponent_team_id.map(teams).values
        eh, ea, pc = predict(be, bp, n, h, a, d.b2b.values, d.b2b_a.values)
        e = d.copy(); e["ph"], e["pa"], e["pace_hat"] = eh*pc/100, ea*pc/100, pc; rows.append(e)
    return pd.concat(rows)

def run(dirp, sqlite, closing, out, first=2018, last=2027):
    T = load(dirp, range(first, last+1)); teams = {t:i for i,t in enumerate(sorted(T.team_id.unique()))}; n = len(teams)
    ab = T.groupby("team_id").agg(ab=("team_abbreviation","last"), nm=("team_display_name","last"))
    G = games_frame(T)
    tune = {}
    for HL in (45, 75, 120):
        for lam in (3, 8, 16):
            e = walk(T, G[(G.season == 2021)], teams, HL, lam); tune[(HL, lam)] = float((((e.ph-e.pa) - (e.team_score-e.opponent_team_score))**2).mean())
    HL, lam = min(tune, key=tune.get)
    e = walk(T, G[G.season >= 2021], teams, HL, lam); e["res"] = e.team_score - e.opponent_team_score; e["tot"] = e.team_score + e.opponent_team_score; e["mu"] = e.ph - e.pa; e["tmu"] = e.ph + e.pa
    c = pd.read_parquet(closing).drop_duplicates("game_id"); c["game_id"] = c.game_id.astype("int64"); e["game_id"] = e.game_id.astype("int64")
    e = e.merge(c[["game_id","home_point","over_under"]], on="game_id", how="left"); e["sp"] = -e.home_point
    # momios de línea de dinero históricos (SBR) por fecha+local
    con = sqlite3.connect(sqlite); ml = []
    for t in [x[0] for x in con.execute("select name from sqlite_master where type='table'")]:
        try: ml.append(pd.read_sql(f'select Date,Home,ML_Home,ML_Away from "{t}"', con))
        except Exception: pass
    ml = pd.concat(ml); ml["date"] = pd.to_datetime(ml.Date, errors="coerce", format="mixed"); ml["ML_Home"] = pd.to_numeric(ml.ML_Home, errors="coerce"); ml["ML_Away"] = pd.to_numeric(ml.ML_Away, errors="coerce"); ml["Home"] = ml.Home.replace({"Los Angeles Clippers":"LA Clippers"}); ml = ml.dropna(subset=["date","ML_Home","ML_Away"]).drop_duplicates(["date","Home"])
    e = e.merge(ml[["date","Home","ML_Home","ML_Away"]], left_on=["date","team_display_name"], right_on=["date","Home"], how="left")
    tr = e[e.season == 2021]; sm = float((tr.res-tr.mu).std()); st = float((tr.tot-tr.tmu).std())
    te = e[(e.season >= 2022) & e.sp.notna()].copy(); y = (te.res > 0).astype(float).values
    te["p"] = norm.cdf(te.mu/sm); s_mkt = float((tr.res-tr.sp).std()) if tr.sp.notna().sum() > 300 else 12.5
    te["q"] = norm.cdf(te.sp/s_mkt); ok = te.ML_Home.notna() & (te.ML_Home.abs() >= 100) & (te.ML_Away.abs() >= 100); dv = devig(np.c_[american_to_decimal(te.ML_Home[ok]), american_to_decimal(te.ML_Away[ok])])[:,0]; te.loc[ok, "q"] = dv
    te["y"] = y; te["b"] = np.nan
    for s in sorted(te.season.unique())[1:]:
        p = te[te.season < s]; w = fit_logistic(np.c_[logit(p.q), logit(p.p)], p.y.values); m = te.season == s; te.loc[m,"b"] = sigmoid(w[0]+w[1]*logit(te.q[m])+w[2]*logit(te.p[m]))
    w = fit_logistic(np.c_[logit(te.q), logit(te.p)], te.y.values); v = te[te.b.notna()]; base = np.full(len(v), te[te.season < v.season.min()].y.mean())
    met = {k: {"brier": round(brier(x, v.y),4), "logloss": round(logloss(x, v.y),4), "ece": ece(x, v.y)} for k, x in (("modelo",v.p),("mercado",v.q),("combinado",v.b),("base",base))}
    # anclaje de línea: cuánto del desacuerdo modelo-mercado se materializa
    past = te; km = float(np.dot(past.mu-past.sp, past.res-past.sp)/np.dot(past.mu-past.sp, past.mu-past.sp)); tt = te[te.over_under.notna()]; kt = float(np.dot(tt.tmu-tt.over_under, tt.tot-tt.over_under)/np.dot(tt.tmu-tt.over_under, tt.tmu-tt.over_under))
    s_res = float((te.res-te.sp).std()); s_tot = float((tt.tot-tt.over_under).std())
    vv = v[v.ML_Home.notna() & (v.ML_Home.abs() >= 100) & (v.ML_Away.abs() >= 100)]
    def bets(p):
        r=[]
        for ph, mh, ma, yy in zip(p, american_to_decimal(vv.ML_Home), american_to_decimal(vv.ML_Away), vv.y):
            eh, ea = ph*mh-1, (1-ph)*ma-1
            if max(eh, ea) > .03: r.append((mh-1 if yy else -1) if eh >= ea else (ma-1 if not yy else -1))
        return roi_summary(r)
    pc = 1-norm.cdf((te.sp-te.mu)/sm); dd = te.res-te.sp; nz = dd != 0; r = [0 if x == 0 else (.909 if (x>0)==(p>.5) else -1) for p, x in zip(pc, dd) if max(p,1-p)*1.909-1 > .03]
    ats = {"brier": round(brier(pc[nz], dd[nz]>0),4), "logloss": round(logloss(pc[nz], dd[nz]>0),4), "base_logloss": .6931, "roi": roi_summary(r)}
    po = 1-norm.cdf((tt.over_under-tt.tmu)/st); dd = tt.tot-tt.over_under; nz = dd != 0; r = [0 if x == 0 else (.909 if (x>0)==(p>.5) else -1) for p, x in zip(po, dd) if max(p,1-p)*1.909-1 > .03]
    tot = {"brier": round(brier(po[nz], dd[nz]>0),4), "logloss": round(logloss(po[nz], dd[nz]>0),4), "base_logloss": .6931, "roi": roi_summary(r)}
    mae = {"modelo_margen": round(float((te.res-te.mu).abs().mean()),2), "mercado_margen": round(float((te.res-te.sp).abs().mean()),2), "modelo_total": round(float((tt.tot-tt.tmu).abs().mean()),2), "mercado_total": round(float((tt.tot-tt.over_under).abs().mean()),2)}
    cur = e[e.season == last]; cur_met = {"n": len(cur), "logloss": round(logloss(norm.cdf(cur.mu/sm), cur.res>0),4), "acierto": round(float(((cur.mu>0)==(cur.res>0)).mean()),4), "mae": round(float((cur.res-cur.mu).abs().mean()),2)}
    # reparto por cuartos desde el calendario
    now = T.date.max()+pd.Timedelta(days=1); be, bp = fit(T, now, teams, HL, lam)
    S = pd.read_parquet(f"{dirp}/sched_{last}.parquet"); S["date"] = pd.to_datetime(S.game_date)
    C = T[T.season == last]; tm = {}
    for tid, i in teams.items():
        d = C[C.team_id == tid]
        if not len(d): continue
        def agg(x):
            s = x.sum(numeric_only=True); f = lambda v, k=1: round(float(v), k)
            return {"n": len(x), "w": int((x.team_score > x.opponent_team_score).sum()), "l": int((x.team_score < x.opponent_team_score).sum()), "ortg": f(100*s.team_score/s.poss), "drtg": f(100*s.opponent_team_score/s.poss), "pace": f(s.poss/len(x)), "efg": f(100*(s.field_goals_made+.5*s.three_point_field_goals_made)/s.field_goals_attempted), "ts": f(100*s.team_score/(2*(s.field_goals_attempted+.44*s.free_throws_attempted))), "tov": f(100*s.tov/s.poss), "orb": f(100*s.offensive_rebounds/(s.offensive_rebounds+s.o_defensive_rebounds)), "drb": f(100*s.defensive_rebounds/(s.defensive_rebounds+s.o_offensive_rebounds)), "ftr": f(100*s.free_throws_attempted/s.field_goals_attempted), "p3": f(100*s.three_point_field_goals_made/s.three_point_field_goals_attempted), "p3a": f(100*s.three_point_field_goals_attempted/s.field_goals_attempted), "op3": f(100*s.o_three_point_field_goals_made/s.o_three_point_field_goals_attempted), "oefg": f(100*(s.o_field_goals_made+.5*s.o_three_point_field_goals_made)/s.o_field_goals_attempted), "paint": f(s.points_in_paint/len(x)), "fb": f(s.fast_break_points/len(x))}
        lastg = d.date.max()
        tm[ab.ab[tid]] = {"id": str(tid), "n": ab.nm[tid], "off": round(float(be[4+i]),2), "def": round(float(be[4+n+i]),2), "pace": round(float(bp[1+i]),2), "last_game": str(lastg.date()), "s": agg(d), "l5": agg(d.tail(5)), "l10": agg(d.tail(10)), "l15": agg(d.tail(15)), "l20": agg(d.tail(20)), "home": agg(d[d.home==1]), "away": agg(d[d.home==0]), "last": [[str(r.date.date()), ("vs " if r.home else "@ ")+r.opponent_team_abbreviation, int(r.team_score), int(r.opponent_team_score)] for r in d.tail(10).itertuples()]}
    logos = {}
    for r in S.itertuples(): logos[r.home_abbreviation] = "#"+str(r.home_color)
    for k in tm: tm[k]["c"] = logos.get(k)
    games = [{"id": f"nba-{r.game_id}", "espn": str(r.game_id), "utc": str(r.game_date_time) if 'T' in str(r.date) else str(r.start_date), "raw": str(r.start_date), "h": r.home_abbreviation, "a": r.away_abbreviation, "hs": int(r.home_score) if r.status_type_completed else None, "as": int(r.away_score) if r.status_type_completed else None, "st": r.status_type_name, "venue": r.venue_full_name, "city": r.venue_address_city, "neutral": bool(r.neutral_site)} for r in S.itertuples()]
    params = {"b0": float(be[0]), "hca": float(be[1]), "b2b": float(be[2]), "ob2b": float(be[3]), "p0": float(bp[0]), "sm": sm, "st": st, "s_res": s_res, "s_tot": s_tot, "s_mkt": s_mkt, "km": max(0., km), "kt": max(0., kt), "blend": w.tolist(), "HL": HL, "lam": lam, "asof": str(T.date.max().date())}
    val = {"sport": "NBA", "periodo": f"{int(v.season.min())-1}–{int(v.season.max())}", "n": len(v), "ml": met, "roi_modelo": bets(vv.p.values), "roi_combinado": bets(vv.b.values), "ats": ats, "total": tot, "mae": mae, "cal_modelo": calibration(v.p, v.y), "cal_mercado": calibration(v.q, v.y), "cal_combinado": calibration(v.b, v.y), "season": [{"s": int(s), "modelo": round(logloss(d.p,d.y),4), "mercado": round(logloss(d.q,d.y),4), "n": len(d)} for s,d in te.groupby("season")], "blend": w.round(3).tolist(), "km": round(km,3), "kt": round(kt,3), "temporada_actual": cur_met, "tuning": {"HL": HL, "lambda": lam, "periodo": "2020–21"}}
    return {"params": params, "teams": tm, "games": games}, val, (T, teams, be, bp)
