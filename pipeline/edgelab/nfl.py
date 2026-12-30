"""NFL: ratings ofensivos/defensivos por ridge con decaimiento temporal, márgenes con números clave y validación walk-forward."""
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo
from scipy.stats import norm
from .common import *

NAMES = {"ARI":"Arizona Cardinals","ATL":"Atlanta Falcons","BAL":"Baltimore Ravens","BUF":"Buffalo Bills","CAR":"Carolina Panthers","CHI":"Chicago Bears","CIN":"Cincinnati Bengals","CLE":"Cleveland Browns","DAL":"Dallas Cowboys","DEN":"Denver Broncos","DET":"Detroit Lions","GB":"Green Bay Packers","HOU":"Houston Texans","IND":"Indianapolis Colts","JAX":"Jacksonville Jaguars","KC":"Kansas City Chiefs","LA":"Los Angeles Rams","LAC":"Los Angeles Chargers","LV":"Las Vegas Raiders","MIA":"Miami Dolphins","MIN":"Minnesota Vikings","NE":"New England Patriots","NO":"New Orleans Saints","NYG":"New York Giants","NYJ":"New York Jets","PHI":"Philadelphia Eagles","PIT":"Pittsburgh Steelers","SEA":"Seattle Seahawks","SF":"San Francisco 49ers","TB":"Tampa Bay Buccaneers","TEN":"Tennessee Titans","WAS":"Washington Commanders"}
FIX = {"OAK":"LV","SD":"LAC","STL":"LA"}

def load(path):
    g = pd.read_csv(path, low_memory=False)
    for c in ("home_team","away_team"): g[c] = g[c].replace(FIX)
    g["date"] = pd.to_datetime(g.gameday); g["neutral"] = (g.location == "Neutral").astype(int)
    g["rest"] = (g.home_rest - g.away_rest).clip(-7, 7).fillna(0)
    return g.sort_values(["date","gametime"]).reset_index(drop=True)

def design(g, idx):
    n, t = len(g), len(idx); X = np.zeros((2*n, 2+2*t)); h = g.home_team.map(idx).values; a = g.away_team.map(idx).values; r = np.arange(n)
    X[:, 0] = 1; X[:n, 1] = 1 - g.neutral.values
    X[r, 2+h] = 1; X[r, 2+t+a] = 1; X[n+r, 2+a] = 1; X[n+r, 2+t+h] = 1
    return X, np.r_[g.home_score.values, g.away_score.values]

def fit(played, asof, HL, lam):
    teams = sorted(NAMES); idx = {t:i for i,t in enumerate(teams)}
    d = played[(played.date < asof) & (played.date > asof - pd.Timedelta(days=HL*6))]
    X, y = design(d, idx); w = np.tile(.5 ** ((asof - d.date).dt.days.values / HL), 2)
    b = ridge(X, y, w, np.r_[1e-6, 1e-6, np.full(2*len(teams), lam)])
    return b, idx

def predict(b, idx, g):
    t = len(idx); h = g.home_team.map(idx).values; a = g.away_team.map(idx).values
    ph = b[0] + b[1]*(1-g.neutral.values) + b[2+h] + b[2+t+a]; pa = b[0] + b[2+a] + b[2+t+h]
    return ph, pa

def walk(g, seasons, HL, lam):
    played = g[g.home_score.notna()]; out = []
    for s in seasons:
        for wk, d in g[(g.season == s) & g.home_score.notna()].groupby("week"):
            b, idx = fit(played, d.date.min(), HL, lam); ph, pa = predict(b, idx, d)
            e = d.copy(); e["ph"], e["pa"] = ph, pa; out.append(e)
    e = pd.concat(out); e["m_hat"] = e.ph - e.pa; e["t_hat"] = e.ph + e.pa
    return e

def key_weights(margins, mu, sigma):
    """Cociente frecuencia observada / normal para |margen| 0..24: captura 3, 7, 10, 14."""
    k = np.arange(-60, 61); exp = np.zeros(61); obs = np.bincount(np.abs(margins).astype(int), minlength=61)[:61].astype(float)
    for m in mu:
        p = norm.pdf(k, m, sigma); np.add.at(exp, np.abs(k), p / p.sum())
    w = (obs + 5) / (exp + 5); w[25:] = 1; return w

def margin_pmf(mu, sigma, w):
    k = np.arange(-60, 61); p = norm.pdf(k, mu, sigma) * w[np.abs(k)]; return k, p / p.sum()

def cover_probs(mu, sigma, w, spread):
    """spread_line de nflverse: puntos por los que es favorito el local. Devuelve (gana, push) del local -spread."""
    k, p = margin_pmf(mu, sigma, w); return p[k > spread].sum(), p[k == spread].sum()

def run(path, out):
    g = load(path); last = int(g.season.max())
    grid = [(HL, lam) for HL in (120, 200, 300, 420) for lam in (2, 5, 10)]
    tune = {}
    for HL, lam in grid:
        e = walk(g, range(2006, 2013), HL, lam); tune[(HL, lam)] = float(((e.m_hat - e.result) ** 2).mean())
    HL, lam = min(tune, key=tune.get)
    e = walk(g, range(2006, last+1), HL, lam)
    # coeficientes de descanso y encogimiento ajustados SOLO en 2006-2012
    tr = e[e.season < 2013]; A = np.c_[tr.m_hat, tr.rest]; c = np.linalg.lstsq(A, tr.result.values, rcond=None)[0]
    At = np.c_[np.ones(len(tr)), tr.t_hat]; ct = np.linalg.lstsq(At, tr.total.values, rcond=None)[0]
    e["mu"] = c[0]*e.m_hat + c[1]*e.rest; e["tot"] = ct[0] + ct[1]*e.t_hat
    tr = e[e.season < 2013]; sm = float((tr.result - tr.mu).std()); st = float((tr.total - tr.tot).std())
    kw = key_weights(tr.result.values, tr.mu.values, sm)
    ev = e[(e.season >= 2013) & e.home_moneyline.notna() & e.away_moneyline.notna()].copy()
    P = np.array([cover_probs(m, sm, kw, 0) for m in ev.mu]); ev["p"] = P[:,0] + P[:,1]/2
    dh, da = american_to_decimal(ev.home_moneyline), american_to_decimal(ev.away_moneyline)
    ev["q"] = devig(np.c_[dh, da])[:,0]; ev["y"] = np.where(ev.result > 0, 1., np.where(ev.result < 0, 0., .5))
    # sigma de mercado: el spread como media -> prob
    tr2 = e[(e.season < 2013) & e.spread_line.notna()]; s_mkt = float((tr2.result - tr2.spread_line).std())
    # stacking temporal
    ev["b"] = np.nan; w = None
    for s in sorted(ev.season.unique()):
        p = ev[(ev.season < s) & (ev.y != .5)]
        if len(p) > 400:
            w = fit_logistic(np.c_[logit(p.q), logit(p.p)], p.y.values)
            m = ev.season == s; ev.loc[m, "b"] = sigmoid(w[0] + w[1]*logit(ev.q[m]) + w[2]*logit(ev.p[m]))
    full = ev[ev.y != .5]; w = fit_logistic(np.c_[logit(full.q), logit(full.p)], full.y.values)
    te = ev[ev.b.notna() & (ev.y != .5)]
    base = np.full(len(te), full[full.season < te.season.min()].y.mean())
    met = {n: {"brier": round(brier(v, te.y), 4), "logloss": round(logloss(v, te.y), 4), "ece": ece(v, te.y)} for n, v in (("modelo", te.p), ("mercado", te.q), ("combinado", te.b), ("base", base))}
    # ROI contra cierre
    def bets(prob_h, thr=.03):
        dh, da = american_to_decimal(te.home_moneyline), american_to_decimal(te.away_moneyline)
        eh, ea = prob_h*dh-1, (1-prob_h)*da-1; r = []
        for a, b_, dhh, daa, y in zip(eh, ea, dh, da, te.y):
            if a > thr and a >= b_: r.append(dhh-1 if y == 1 else -1)
            elif b_ > thr: r.append(daa-1 if y == 0 else -1)
        return roi_summary(r)
    sp = e[(e.season >= 2013) & e.spread_line.notna()].copy(); cov = np.array([cover_probs(m, sm, kw, s) for m, s in zip(sp.mu, sp.spread_line)])
    sp["pc"] = cov[:,0] / (1 - cov[:,1]); ho = np.where(sp.home_spread_odds.notna(), american_to_decimal(sp.home_spread_odds.fillna(-110)), 1.909); ao = np.where(sp.away_spread_odds.notna(), american_to_decimal(sp.away_spread_odds.fillna(-110)), 1.909)
    diff = sp.result - sp.spread_line; r = []
    for pc, h_, a_, dd in zip(sp.pc, ho, ao, diff):
        eh, ea = pc*h_-1, (1-pc)*a_-1
        if max(eh, ea) > .03: r.append(0 if dd == 0 else ((h_-1 if dd > 0 else -1) if eh >= ea else (a_-1 if dd < 0 else -1)))
    nz = diff != 0; ats = {"brier": round(brier(sp.pc[nz], diff[nz] > 0), 4), "logloss": round(logloss(sp.pc[nz], diff[nz] > 0), 4), "base_logloss": .6931, "roi": roi_summary(r)}
    to = e[(e.season >= 2013) & e.total_line.notna()].copy(); po = 1 - norm.cdf(np.floor(to.total_line)+.5, to.tot, st); pu = norm.cdf(np.ceil(to.total_line)-.5, to.tot, st); to["po"] = po/(po+pu); dd = to.total - to.total_line; nz = dd != 0
    r = [0 if x == 0 else (.909 if (x > 0) == (p > .5) else -1) for p, x in zip(to.po, dd) if max(p, 1-p)*1.909-1 > .03]
    tot = {"brier": round(brier(to.po[nz], dd[nz] > 0), 4), "logloss": round(logloss(to.po[nz], dd[nz] > 0), 4), "base_logloss": .6931, "roi": roi_summary(r)}
    mae = {"modelo_margen": round(float((sp.result-sp.mu).abs().mean()),2), "mercado_margen": round(float((sp.result-sp.spread_line).abs().mean()),2), "modelo_total": round(float((to.total-to.tot).abs().mean()),2), "mercado_total": round(float((to.total-to.total_line).abs().mean()),2)}
    dm = sp.mu-sp.spread_line; km = float(np.dot(dm, sp.result-sp.spread_line)/np.dot(dm, dm)); dt = to.tot-to.total_line; kt = float(np.dot(dt, to.total-to.total_line)/np.dot(dt, dt))
    s_res = float((sp.result-sp.spread_line).std()); s_tot = float((to.total-to.total_line).std()); kwm = key_weights(sp.result.values, sp.spread_line.values, s_res)
    by_season = [{"s": int(s), "modelo": round(logloss(d.p, d.y),4), "mercado": round(logloss(d.q, d.y),4), "n": len(d)} for s, d in te.groupby("season")]
    # ratings actuales
    now = g[g.home_score.isna()].date.min(); b, idx = fit(g[g.home_score.notna()], now, HL, lam); t = len(idx)
    cur = g[(g.season == last)]; ratings = {}
    for tm, i in idx.items():
        ph = cur[(cur.home_team == tm) & cur.home_score.notna()]; pa = cur[(cur.away_team == tm) & cur.home_score.notna()]
        W = int((ph.result > 0).sum() + (pa.result < 0).sum()); L = int((ph.result < 0).sum() + (pa.result > 0).sum()); T = int((ph.result == 0).sum() + (pa.result == 0).sum())
        rows = sorted([(r.date, r.home_score, r.away_score, r.result - (r.spread_line or 0), r.total-r.total_line, "vs "+r.away_team) for r in ph.itertuples()] + [(r.date, r.away_score, r.home_score, -(r.result - (r.spread_line or 0)), r.total-r.total_line, "@ "+r.home_team) for r in pa.itertuples()])
        ratings[tm] = {"n": NAMES[tm], "off": round(float(b[2+i]),2), "def": round(float(b[2+t+i]),2), "w": W, "l": L, "t": T, "pf": round(float(np.mean([r[1] for r in rows])),1), "pa": round(float(np.mean([r[2] for r in rows])),1), "ats": [int(sum(r[3] > 0 for r in rows)), int(sum(r[3] < 0 for r in rows)), int(sum(r[3] == 0 for r in rows))], "ou": [int(sum(r[4] > 0 for r in rows)), int(sum(r[4] < 0 for r in rows))], "hw": [int((ph.result > 0).sum()), int((ph.result < 0).sum())], "aw": [int((pa.result < 0).sum()), int((pa.result > 0).sum())], "last": [[str(r[0].date()), r[5], int(r[1]), int(r[2])] for r in rows[-10:]]}
    params = {"mu": float(b[0]), "hfa": float(b[1]), "c": c.tolist(), "ct": ct.tolist(), "sm": sm, "st": st, "kw": kw[:25].round(4).tolist(), "kwm": kwm[:25].round(4).tolist(), "km": max(0., km), "kt": max(0., kt), "s_res": s_res, "s_tot": s_tot, "blend": w.tolist(), "s_mkt": s_mkt, "HL": HL, "lam": lam}
    games = []
    for r in cur.itertuples():
        f = lambda v: None if pd.isna(v) else (float(v) if isinstance(v, float) else v)
        games.append({"id": f"nfl-{r.espn}", "espn": str(int(r.espn)) if not pd.isna(r.espn) else None, "wk": int(r.week), "type": r.game_type, "utc": pd.Timestamp(f"{r.date.date()} {r.gametime if isinstance(r.gametime, str) else '13:00'}", tz=ZoneInfo("America/New_York")).tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"), "h": r.home_team, "a": r.away_team, "hs": f(r.home_score), "as": f(r.away_score), "venue": r.stadium, "roof": f(r.roof), "surf": f(r.surface), "rest": [int(r.home_rest), int(r.away_rest)], "div": int(r.div_game), "neutral": int(r.neutral), "spread": f(r.spread_line), "total": f(r.total_line), "mlh": f(r.home_moneyline), "mla": f(r.away_moneyline), "sph": f(r.home_spread_odds), "spa": f(r.away_spread_odds), "ov": f(r.over_odds), "un": f(r.under_odds), "qbh": f(r.home_qb_name), "qba": f(r.away_qb_name)})
    val = {"sport": "NFL", "periodo": f"{int(te.season.min())}–{last}", "n": len(te), "ml": met, "roi_modelo": bets(te.p.values), "roi_combinado": bets(te.b.values), "ats": ats, "total": tot, "mae": mae, "cal_modelo": calibration(te.p, te.y), "cal_mercado": calibration(te.q, te.y), "cal_combinado": calibration(te.b, te.y), "season": by_season, "blend": w.round(3).tolist(), "km": round(km,3), "kt": round(kt,3), "tuning": {"HL": HL, "lambda": lam, "periodo": "2006–2012"}}
    dump(f"{out}/nfl.json", {"params": params, "teams": ratings, "games": games}); return val
