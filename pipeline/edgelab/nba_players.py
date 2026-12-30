"""Proyección de jugadores NBA: minutos x tasa por minuto x ajuste de rival, con distribución binomial negativa y cobertura validada."""
import numpy as np, pandas as pd
from scipy.stats import nbinom
from .common import *
STATS = {"pts":"points","reb":"rebounds","ast":"assists","tpm":"three_point_field_goals_made","stl":"steals","blk":"blocks"}
COMBO = {"pra":("pts","reb","ast"),"pr":("pts","reb"),"pa":("pts","ast"),"ra":("reb","ast")}

def load(dirp, seasons):
    P = pd.concat([pd.read_parquet(f"{dirp}/player_box_{s}.parquet") for s in seasons], ignore_index=True)
    P = P[P.season_type.isin([2,3])].copy(); P["date"] = pd.to_datetime(P.game_date)
    P["min"] = pd.to_numeric(P.minutes, errors="coerce")
    for k, c in STATS.items(): P[k] = pd.to_numeric(P[c], errors="coerce")
    P["fga"] = pd.to_numeric(P.field_goals_attempted, errors="coerce"); P["tpa"] = pd.to_numeric(P.three_point_field_goals_attempted, errors="coerce"); P["fta"] = pd.to_numeric(P.free_throws_attempted, errors="coerce"); P["tov"] = pd.to_numeric(P.turnovers, errors="coerce")
    P = P[P["min"] > 0].dropna(subset=list(STATS)).sort_values(["date","game_id"]).drop_duplicates(["game_id","athlete_id"]).reset_index(drop=True)
    for k, cs in COMBO.items(): P[k] = sum(P[c] for c in cs)
    P["pos"] = P.athlete_position_abbreviation.fillna("G").str[0].replace({"P":"G","S":"G"})
    return P

def features(P, hm=6, hr=25, prior=120):
    """Todo con shift(1): solo información anterior al partido."""
    g = P.groupby("athlete_id"); P["min_hat"] = g["min"].transform(lambda s: s.shift(1).ewm(halflife=hm, min_periods=4).mean())
    P["min_sd"] = g["min"].transform(lambda s: s.shift(1).ewm(halflife=12, min_periods=5).std())
    P["gp"] = g.cumcount(); mm = g["min"].transform(lambda s: s.shift(1).ewm(halflife=hr, min_periods=4).mean())
    cols = list(STATS)+list(COMBO); lg = P.groupby("pos")[cols+["min"]].sum(); eff = np.minimum(P.gp, 1.44*hr)*mm
    opp = P.groupby(["opponent_team_id","date","game_id"])[cols+["min"]].sum().reset_index().sort_values("date")
    for k in cols:
        num = g[k].transform(lambda s: s.shift(1).ewm(halflife=hr, min_periods=4).mean()); r0 = P.pos.map(lg[k]/lg["min"])
        P["r_"+k] = (num/mm*eff + r0*prior)/(eff+prior)
        x = opp.groupby("opponent_team_id")[k].transform(lambda s: s.shift(1).ewm(halflife=20, min_periods=5).mean()); L = opp[k].shift(1).ewm(halflife=300, min_periods=30).mean()
        opp["d_"+k] = (x/L).fillna(1)
    P = P.merge(opp[["opponent_team_id","game_id"]+["d_"+k for k in cols]], on=["opponent_team_id","game_id"], how="left")
    return P

def nb_cdf(x, mu, var):
    var = np.maximum(var, mu*1.02+1e-6); p = mu/var; r = mu*p/(1-p); return nbinom.cdf(x, r, p)

def run(dirp, T, teams, first=2024, last=2027):
    P = features(load(dirp, range(first, last+1))); cols = list(STATS)+list(COMBO)
    ok = P.min_hat.notna() & (P.min_hat >= 14) & (P.gp >= 10); tr = P[ok & (P.season <= last-2)]; te = P[ok & (P.season >= last-1)].copy()
    par, val = {}, {}
    for k in cols:
        z = tr["d_"+k]-1; base = tr.min_hat*tr["r_"+k]; e = float(np.clip(np.dot(base*z, tr[k]-base)/np.dot(base*z, base*z), 0, 1)); mu = base*(1+e*z); sc = float(tr[k].sum()/mu.sum())
        A = np.c_[mu*sc, (mu*sc)**2]; v = np.linalg.lstsq(A, (tr[k]-mu*sc)**2, rcond=None)[0]; par[k] = {"opp": round(e,3), "sc": round(sc,4), "v1": round(float(v[0]),4), "v2": round(float(v[1]),4)}
        m = te.min_hat*te["r_"+k]*(1+e*(te["d_"+k]-1))*sc; te["m_"+k] = m; var = v[0]*m+v[1]*m**2
        avg = te.groupby(["athlete_id","season"])[k].transform(lambda s: s.shift(1).expanding(5).mean()); q = avg.notna()
        line = np.floor(avg[q])+.5; p = 1-nb_cdf(np.floor(line), m[q].values, var[q].values); y = (te[k][q] > line).values
        lo, hi = [nbinom.ppf(a, *(lambda mu,va: (mu*(mu/va)/(1-mu/va), mu/va))(m.values, np.maximum(var.values, m.values*1.02))) for a in (.1,.9)]
        val[k] = {"n": int(q.sum()), "mae": round(float((te[k]-m)[q].abs().mean()),3), "mae_media": round(float((te[k]-avg)[q].abs().mean()),3), "brier": round(brier(p,y),4), "logloss": round(logloss(p,y),4), "ece": ece(p,y), "cob80": round(float(((te[k]>=lo)&(te[k]<=hi)).mean()),3), "cal": calibration(p,y)}
    # estado actual por jugador: añadir una fila ficticia por jugador para usar features con shift
    C = P[P.season == last]; lg = P.groupby("pos")[cols+["min"]].sum(); out = {}; cur_def = {}
    O = C.groupby(["opponent_team_abbreviation","date"])[cols].sum().reset_index()
    for tm, d in O.groupby("opponent_team_abbreviation"): cur_def[tm] = {k: round(float(d[k].ewm(halflife=20).mean().iloc[-1]/O[k].mean()),4) for k in cols}
    allp = P[P.athlete_id.isin(C.athlete_id.unique())]
    for aid, d in allp.groupby("athlete_id"):
        c = d[d.season == last]; tm = c.team_abbreviation.iloc[-1]
        if len(c) < 5 or c["min"].tail(10).mean() < 12 or tm not in cur_def: continue
        mm = d["min"].ewm(halflife=25).mean().iloc[-1]; eff = min(len(d), 36)*mm; pos = c.pos.iloc[-1]
        tg = T[(T.team_id == c.team_id.iloc[-1]) & (T.season == last)]; s = c.merge(tg[["game_id","field_goals_attempted","free_throws_attempted","tov"]], on="game_id", suffixes=("","_t"))
        usg = 100*((s.fga+.44*s.fta+s.tov).sum()*48)/((s["min"]*(s.field_goals_attempted_t if "field_goals_attempted_t" in s else s.field_goals_attempted)).sum()+.44*(s["min"]*(s.free_throws_attempted_t if "free_throws_attempted_t" in s else s.free_throws_attempted)).sum()+(s["min"]*s.tov_t).sum()) if len(s) else np.nan
        out[str(aid)] = {"n": c.athlete_display_name.iloc[-1], "t": tm, "pos": c.athlete_position_abbreviation.iloc[-1], "gp": len(c), "gs": int(c.starter.sum()), "last": str(c.date.max().date()), "min": round(float(d["min"].ewm(halflife=6).mean().iloc[-1]),1), "msd": round(float(d["min"].ewm(halflife=12).std().iloc[-1]),1), "usg": round(float(usg),1), "ts": round(float(100*c.pts.sum()/max(1,2*(c.fga.sum()+.44*c.fta.sum()))),1), "r": {k: round(float((d[k].ewm(halflife=25).mean().iloc[-1]/mm*eff + lg[k][pos]/lg["min"][pos]*120)/(eff+120)),5) for k in cols}, "avg": {k: round(float(c[k].mean()),1) for k in cols+["min","fga","tpa"]}}
    gid = {g:i for i,g in enumerate(sorted(C.game_id.unique()))}; gd = C.drop_duplicates("game_id").set_index("game_id")
    log = {"g": [[str(gd.date[g].date())] for g in gid], "r": [[int(r.athlete_id), gid[r.game_id], r.opponent_team_abbreviation, int(r.home_away == "home"), int(r.min), int(r.pts), int(r.reb), int(r.ast), int(r.tpm), int(r.stl), int(r.blk), int(r.fga), int(r.tpa), int(bool(r.starter))] for r in C.itertuples() if str(r.athlete_id) in out]}
    # doble-doble / triple-doble: correlación gaussiana de residuales estandarizados
    R = np.corrcoef(np.c_[[((te[k]-te["m_"+k])/np.sqrt(par[k]["v1"]*te["m_"+k]+par[k]["v2"]*te["m_"+k]**2)).values for k in ("pts","reb","ast")]]).round(3).tolist()
    return {"params": par, "corr": R, "opp": cur_def, "players": out}, log, {k: v for k, v in val.items()}
