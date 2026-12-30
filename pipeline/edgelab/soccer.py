"""Fútbol: Poisson ponderado + Dixon-Coles, córners/tarjetas/tiros con binomial negativa, y validación walk-forward contra cuotas reales."""
import numpy as np, pandas as pd, json
from scipy.optimize import minimize
from scipy.stats import poisson, nbinom
from .common import *
LG = {"E0":("Premier League","premier-league","en"),"SP1":("LaLiga","la-liga","es"),"I1":("Serie A","serie-a","it"),"D1":("Bundesliga","bundesliga","de"),"F1":("Ligue 1","ligue-1","fr")}
K = 11

def load(datadir):
    c = pd.read_csv(f"{datadir}/clubmatches.csv", low_memory=False).rename(columns={"MatchDate":"date","HomeTeam":"h","AwayTeam":"a","FTHome":"hg","FTAway":"ag","HomeShots":"hs","AwayShots":"as_","HomeTarget":"hst","AwayTarget":"ast","HomeCorners":"hc","AwayCorners":"ac","HomeYellow":"hy","AwayYellow":"ay","HomeRed":"hr","AwayRed":"ar","HTHome":"hth","HTAway":"hta"})
    c["date"] = pd.to_datetime(c.date); new = []
    for d, (_, slug, _) in LG.items():
        x = pd.read_csv(f"{datadir}/soc/{slug}.csv").rename(columns={"Date":"date","HomeTeam":"h","AwayTeam":"a","FTHG":"hg","FTAG":"ag","HS":"hs","AS":"as_","HST":"hst","AST":"ast","HC":"hc","AC":"ac","HY":"hy","AY":"ay","HR":"hr","AR":"ar","HTHG":"hth","HTAG":"hta"})
        x["date"] = pd.to_datetime(x.date); x["Division"] = d; new.append(x[x.hg.notna()])
    n = pd.concat(new); key = set(zip(c.Division, c.date, c.h)); n = n[[k not in key for k in zip(n.Division, n.date, n.h)]]
    c = pd.concat([c, n], ignore_index=True); c = c[c.hg.notna()].sort_values("date").reset_index(drop=True)
    c["season"] = np.where(c.date.dt.month >= 7, c.date.dt.year, c.date.dt.year-1); return c

def fit_pois(d, asof, HL, lam, hc="hg", ac="ag", w0=None):
    """Regresión de Poisson ponderada (Newton) log λ = μ + casa + ataque_i + defensa_j con penalización ridge."""
    d = d[d[hc].notna() & d[ac].notna()]; teams = sorted(set(d.h)|set(d.a)); ix = {t:i for i,t in enumerate(teams)}; n, t = len(d), len(teams)
    h, a = d.h.map(ix).values, d.a.map(ix).values; r = np.arange(n); X = np.zeros((2*n, 2+2*t)); X[:,0]=1; X[:n,1]=1; X[r,2+h]=1; X[r,2+t+a]=1; X[n+r,2+a]=1; X[n+r,2+t+h]=1
    y = np.r_[d[hc].values, d[ac].values].astype(float); w = np.tile(.5**((asof-d.date).dt.days.values/HL), 2)
    b = np.zeros(X.shape[1]); b[0] = np.log(max(.05, np.average(y, weights=w))); R = np.r_[0,0,np.full(2*t,lam)]
    for _ in range(12):
        m = np.exp(np.clip(X@b, -6, 6)); g = X.T@(w*(m-y))+R*b; H = (X.T*(w*m))@X+np.diag(R+1e-9); s = np.linalg.solve(H, g); b -= s
        if np.abs(s).max() < 1e-6: break
    return b, ix, t

def lam_of(b, ix, t, h, a):
    f = lambda x: np.array([ix.get(z, -1) for z in x]); i, j = f(h), f(a); A = np.r_[b[2:2+t], b[2:2+t].min()*.6]; D = np.r_[b[2+t:], b[2+t:].max()*.6]
    return np.exp(b[0]+b[1]+A[i]+D[j]), np.exp(b[0]+A[j]+D[i])

def matrix(l, m, rho):
    k = np.arange(K); P = poisson.pmf(k[None,:,None], l[:,None,None])*poisson.pmf(k[None,None,:], m[:,None,None])
    P[:,0,0] *= 1-l*m*rho; P[:,0,1] *= 1+l*rho; P[:,1,0] *= 1+m*rho; P[:,1,1] *= 1-rho
    P = np.clip(P, 0, None); return P/P.sum((1,2), keepdims=True)

def markets(P):
    i, j = np.indices((K, K)); return np.c_[P[:, i>j].sum(1), P[:, i==j].sum(1), P[:, i<j].sum(1)], P[:, i+j>2].sum(1), P[:, (i>0)&(j>0)].sum(1)

def walk(c, HL, lam, seasons, cols=("hg","ag")):
    out = []
    for s in seasons:
        for wk, d in c[c.season == s].groupby(pd.Grouper(key="date", freq="W-WED")):
            if not len(d): continue
            as0 = d.date.min(); past = c[(c.date < as0) & (c.date > as0-pd.Timedelta(days=HL*5))]
            if len(past) < 200: continue
            b, ix, t = fit_pois(past, as0, HL, lam, *cols); l, m = lam_of(b, ix, t, d.h, d.a); e = d.copy(); e["l"], e["m"] = l, m; out.append(e)
    return pd.concat(out)

def run(datadir, last=2026):
    C = load(datadir); L = {d: C[C.Division == d] for d in LG}; tune = {}
    for HL in (180, 330, 500):
        for lam in (1., 3.):
            ll = []
            for d in ("E0","SP1"):
                e = walk(L[d], HL, lam, (2016, 2017)); P, _, _ = markets(matrix(e.l.values, e.m.values, -.05)); y = np.where(e.hg>e.ag, 0, np.where(e.hg==e.ag, 1, 2)); ll.append(multi_logloss(P, y))
            tune[(HL, lam)] = float(np.mean(ll))
    HL, lam = min(tune, key=tune.get); E = {d: walk(L[d], HL, lam, range(2016, last+1)) for d in LG}; rho = {}
    for d, e in E.items():
        t = e[e.season < 2019]; ij = (t.hg.clip(0,K-1).astype(int).values, t.ag.clip(0,K-1).astype(int).values)
        rho[d] = float(min(np.arange(-.16, .061, .01), key=lambda r: -np.log(np.clip(matrix(t.l.values, t.m.values, r)[np.arange(len(t)), ij[0], ij[1]], 1e-9, 1)).mean()))
    rows = []
    for d, e in E.items():
        P, ov, bt = markets(matrix(e.l.values, e.m.values, rho[d])); e = e.copy(); e[["pH","pD","pA"]] = P; e["pO"], e["pB"] = ov, bt; e["lg"] = d; rows.append(e)
    A = pd.concat(rows); A["y"] = np.where(A.hg>A.ag, 0, np.where(A.hg==A.ag, 1, 2)); A["yo"] = (A.hg+A.ag > 2).astype(float); A["yb"] = ((A.hg>0)&(A.ag>0)).astype(float)
    o = A[(A.OddHome > 1) & (A.OddDraw > 1) & (A.OddAway > 1)].copy(); Q = devig(o[["OddHome","OddDraw","OddAway"]].values); o[["qH","qD","qA"]] = Q
    def nll(x, pm, pq, y):
        z = x[0]*np.log(np.clip(pq,EPS,1))+x[1]*np.log(np.clip(pm,EPS,1)); z -= z.max(1, keepdims=True); p = np.exp(z); p /= p.sum(1, keepdims=True); return multi_logloss(p, y), p
    def stack(pm, pq, y):
        """Pesos no negativos: si el modelo no aporta sobre el mercado, su peso queda en 0 (no se le deja restar)."""
        return minimize(lambda x: nll(x, pm, pq, y)[0], [1., .05], method="L-BFGS-B", bounds=[(0,3),(0,3)]).x
    B = np.full((len(o),3), np.nan); se = o.season.values; PM, PQ, Y = o[["pH","pD","pA"]].values, o[["qH","qD","qA"]].values, o.y.values
    for s in range(2019, last+1):
        tr = se < s; f = stack(PM[tr], PQ[tr], Y[tr]); te = se == s
        if te.any(): B[te] = nll(f, PM[te], PQ[te], Y[te])[1]
    bl = stack(PM, PQ, Y); v = ~np.isnan(B[:,0]); prior = np.bincount(Y[~v], minlength=3)/max(1,(~v).sum())
    M = {k: {"brier": round(multi_brier(p[v], Y[v]),4), "logloss": round(multi_logloss(p[v], Y[v]),4), "ece": ece(p[v].ravel(), np.eye(3)[Y[v]].ravel())} for k, p in (("modelo",PM),("mercado",PQ),("combinado",B),("base",np.tile(prior,(len(o),1))))}
    mx = o[["MaxHome","MaxDraw","MaxAway"]].values; bs = o[["OddHome","OddDraw","OddAway"]].values
    def bets(p, od, thr=.03, lo=1.01, hi=15):
        ev = np.where((od>lo)&(od<hi), p*od-1, -1); i, j = np.where((ev > thr)&v[:,None]); return roi_summary(np.where(Y[i]==j, od[i,j]-1, -1.))
    g = o[v & o.Over25.gt(1) & o.Under25.gt(1)]; qo = devig(g[["Over25","Under25"]].values)[:,0]; tr = o[~v & o.Over25.gt(1) & o.Under25.gt(1)]; bo = fit_logistic(np.c_[logit(devig(tr[["Over25","Under25"]].values)[:,0]), logit(tr.pO)], tr.yo.values) if len(tr) > 300 else np.array([0,1.,0]); 
    if len(tr) > 300 and bo[2] < 0: w1 = fit_logistic(logit(devig(tr[["Over25","Under25"]].values)[:,0])[:,None], tr.yo.values); bo = np.array([w1[0], w1[1], 0.])
    po = sigmoid(bo[0]+bo[1]*logit(qo)+bo[2]*logit(g.pO))
    ou = {k: {"brier": round(brier(p, g.yo),4), "logloss": round(logloss(p, g.yo),4), "ece": ece(p, g.yo)} for k, p in (("modelo",g.pO),("mercado",qo),("combinado",po),("base",np.full(len(g), tr.yo.mean() if len(tr) else .5)))}
    r = []; 
    for p, a, b_, y in zip(g.pO, g.Over25, g.Under25, g.yo):
        eo, eu = p*a-1, (1-p)*b_-1
        if max(eo,eu) > .03: r.append((a-1 if y else -1) if eo >= eu else (b_-1 if not y else -1))
    bb = A[A.season >= 2019]; btts = {"modelo": {"brier": round(brier(bb.pB,bb.yb),4), "logloss": round(logloss(bb.pB,bb.yb),4), "ece": ece(bb.pB,bb.yb)}, "base": {"brier": round(brier(np.full(len(bb), .53),bb.yb),4), "logloss": round(logloss(np.full(len(bb), .53),bb.yb),4)}}
    # búsqueda de precio: consenso sin margen vs mejor cuota, en TODAS las divisiones
    W = C[(C.OddHome>1)&(C.OddDraw>1)&(C.OddAway>1)&(C.MaxHome>1)&(C.MaxDraw>1)&(C.MaxAway>1)&(C.date>="2012-01-01")]; o3 = W[["OddHome","OddDraw","OddAway"]].values; m3 = W[["MaxHome","MaxDraw","MaxAway"]].values; yy = np.where(W.hg>W.ag,0,np.where(W.hg==W.ag,1,2)); good = (m3/o3).max(1) < 1.6; shop = {}
    def powr(od):
        p = 1/od; lo, hi = np.ones(len(p))*.5, np.ones(len(p))*3
        for _ in range(45):
            k = (lo+hi)/2; s = (p**k[:,None]).sum(1); lo = np.where(s>1,k,lo); hi = np.where(s>1,hi,k)
        q = p**((lo+hi)/2)[:,None]; return q/q.sum(1,keepdims=True)
    for nm, q in (("proporcional", devig(o3)), ("potencia", powr(o3))):
        for thr in (.0,.03,.05):
            ev = q*m3-1; i, j = np.where((ev>thr)&good[:,None]&(m3<15)); z = np.where(yy[i]==j, m3[i,j]-1, -1.); s = roi_summary(z); s["ev_prometido"] = round(float(ev[i,j].mean()),4)
            if nm == "potencia" and thr == .03:
                yr = W.date.dt.year.values[i]; s["anual"] = [{"y": int(t), "n": int((yr==t).sum()), "roi": round(float(z[yr==t].mean()),4)} for t in sorted(set(yr)) if (yr==t).sum() > 100]
                rec = yr >= 2024; s["reciente"] = {"desde": 2024, **{k_: v_ for k_, v_ in roi_summary(z[rec]).items() if k_ != "curve"}}
                od = m3[i,j]; s["rango"] = [{"r": f"{a}–{b}", "n": int(((od>=a)&(od<b)).sum()), "roi": round(float(z[(od>=a)&(od<b)].mean()),4)} for a,b in ((1.01,1.5),(1.5,2),(2,3),(3,5),(5,15)) if ((od>=a)&(od<b)).sum() > 50]
            shop[f"{nm}_{int(thr*100)}"] = s
    allm = {"control_max": roi_summary(np.where(yy==0, m3[:,0]-1, -1.)), "n_partidos": int(good.sum())}
    val = {"sport":"Soccer","periodo":f"{2019}–{last}","n":int(v.sum()),"ml":M,"roi_modelo":bets(PM,bs),"roi_combinado":bets(np.nan_to_num(B),bs),"roi_combinado_max":bets(np.nan_to_num(B),mx),"ou25":{"n":len(g),**ou,"roi":roi_summary(r)},"btts":btts,"cal_modelo":calibration(PM[v].ravel(),np.eye(3)[Y[v]].ravel()),"cal_mercado":calibration(PQ[v].ravel(),np.eye(3)[Y[v]].ravel()),"cal_combinado":calibration(B[v].ravel(),np.eye(3)[Y[v]].ravel()),"season":[{"s":int(s),"modelo":round(multi_logloss(PM[v&(se==s)],Y[v&(se==s)]),4),"mercado":round(multi_logloss(PQ[v&(se==s)],Y[v&(se==s)]),4),"n":int((v&(se==s)).sum())} for s in sorted(set(se[v]))],"liga":[{"l":LG[d][0],"modelo":round(multi_logloss(PM[v&(o.lg==d)],Y[v&(o.lg==d)]),4),"mercado":round(multi_logloss(PQ[v&(o.lg==d)],Y[v&(o.lg==d)]),4),"n":int((v&(o.lg==d)).sum())} for d in LG],"blend":bl.round(3).tolist(),"shop":shop,"shop_n":allm["n_partidos"],"tuning":{"HL":HL,"lambda":lam,"periodo":"2016–2018"}}
    # mercados secundarios
    sec, spar = {}, {}
    for nm, (hc, ac, line) in {"corners":("hc","ac",9.5),"tarjetas":("hy","ay",3.5),"tiros":("hs","as_",24.5),"tiros_puerta":("hst","ast",8.5)}.items():
        es = pd.concat([walk(L[d], 400, 6., range(2021, last+1), (hc,ac)) for d in LG]); es = es[es[hc].notna()&es[ac].notna()]; tot = es[hc]+es[ac]; mu = es.l+es.m; tr = es.season < 2023; phi = float((((tot-mu)**2)[tr]/mu[tr]).mean()); phs = float((((es[hc]-es.l)**2)[tr]/es.l[tr]).mean()); te = ~tr
        vr = np.maximum(phi, 1.02); p = 1-nbinom.cdf(np.floor(line), mu[te]/(vr-1), 1/vr) if phi > 1.02 else 1-poisson.cdf(np.floor(line), mu[te]); y = (tot[te] > line).values; b0 = np.full(len(y), (tot[tr] > line).mean())
        sec[nm] = {"linea": line, "n": int(te.sum()), "logloss": round(logloss(p,y),4), "base_logloss": round(logloss(b0,y),4), "brier": round(brier(p,y),4), "ece": ece(p,y), "mae": round(float((tot-mu)[te].abs().mean()),2), "media": round(float(tot[te].mean()),2), "cal": calibration(p,y)}; spar[nm] = {"phi": round(phi,3), "phi_t": round(phs,3)}
    val["secundarios"] = sec
    leagues = {}
    for d, (nm, slug, _) in LG.items():
        c = L[d]; now = c.date.max()+pd.Timedelta(days=1); cur = c[c.season == last]; act = sorted(set(cur.h)|set(cur.a)); b, ix, t = fit_pois(c[c.date > now-pd.Timedelta(days=HL*5)], now, HL, lam)
        S = {k: fit_pois(c[c.date > now-pd.Timedelta(days=1500)], now, 400, 6., *cc) for k, cc in {"corners":("hc","ac"),"tarjetas":("hy","ay"),"tiros":("hs","as_"),"tiros_puerta":("hst","ast")}.items()}
        ht = cur[cur.hth.notna()]; tm = {}
        for z in act:
            H, W_ = cur[cur.h==z], cur[cur.a==z]; mm = lambda a_, b_: round(float((H[a_].sum()+W_[b_].sum())/max(1,len(H)+len(W_))),2); w=int((H.hg>H.ag).sum()+(W_.ag>W_.hg).sum()); dr=int((H.hg==H.ag).sum()+(W_.ag==W_.hg).sum()); n=len(H)+len(W_); q = pd.concat([H,W_]).sort_values("date")
            tm[z] = {"att": round(float(b[2+ix[z]]),4), "def": round(float(b[2+t+ix[z]]),4), "pj": n, "g": w, "e": dr, "p": n-w-dr, "pts": 3*w+dr, "gf": int(H.hg.sum()+W_.ag.sum()), "gc": int(H.ag.sum()+W_.hg.sum()), "s": {"tiros": mm("hs","as_"), "tirosc": mm("as_","hs"), "tp": mm("hst","ast"), "tpc": mm("ast","hst"), "cor": mm("hc","ac"), "corc": mm("ac","hc"), "am": mm("hy","ay"), "roj": mm("hr","ar")}, "sec": {k: [round(float(B_[2+I[z]]),4), round(float(B_[2+T_+I[z]]),4)] for k,(B_,I,T_) in S.items()}, "last": [[str(r.date.date()), ("vs " if r.h==z else "@ ")+(r.a if r.h==z else r.h), int(r.hg if r.h==z else r.ag), int(r.ag if r.h==z else r.hg)] for r in q.tail(10).itertuples()]}
        ref = []
        if "Referee" in cur and cur.Referee.notna().sum() > 50: ref = [[k, len(x), round(float((x.hy+x.ay).mean()),2), round(float((x.hr+x.ar).mean()),2)] for k, x in cur.groupby("Referee") if len(x) >= 3]
        leagues[d] = {"n": nm, "asof": str(c.date.max().date()), "mu": float(b[0]), "home": float(b[1]), "rho": rho[d], "sec": {k: [float(B_[0]), float(B_[1])] for k,(B_,_,_) in S.items()}, "ht": round(float((ht.hth+ht.hta).sum()/(ht.hg+ht.ag).sum()),3), "teams": tm, "refs": sorted(ref, key=lambda x:-x[2]), "res": [[str(r.date.date()), r.h, r.a, int(r.hg), int(r.ag)] for r in cur.itertuples()]}
    # Liga MX: parámetros históricos
    mxd = C[C.Division=="MEX"]; e = walk(mxd, 330, 3., range(2014, 2025)); P, ov, bt = markets(matrix(e.l.values, e.m.values, -.05)); y = np.where(e.hg>e.ag,0,np.where(e.hg==e.ag,1,2)); q = devig(e[["OddHome","OddDraw","OddAway"]].values); te = (e.season>=2019).values
    val["ligamx"] = {"n": int(te.sum()), "periodo": "2019–2024", "modelo": round(multi_logloss(P[te],y[te]),4), "mercado": round(multi_logloss(q[te],y[te]),4), "base": round(multi_logloss(np.tile(np.bincount(y[~te],minlength=3)/(~te).sum(),(te.sum(),1)),y[te]),4), "cal": calibration(P[te].ravel(), np.eye(3)[y[te]].ravel())}
    rc = mxd[mxd.date>="2021-07-01"]; mxp = {"gh": float(rc.hg.mean()), "ga": float(rc.ag.mean()), "rho": -.05}
    return {"params": {"blend": bl.tolist(), "blend_ou": bo.tolist(), "sec": spar, "HL": HL, "lam": lam}, "leagues": leagues, "mx": mxp}, val

def national(datadir):
    """Elo de selecciones + Poisson sobre diferencia de Elo."""
    d = pd.read_csv(f"{datadir}/intl.csv"); d = d[d.home_score.notna()].copy(); d["date"] = pd.to_datetime(d.date); R = {}; dif = []
    Kf = lambda t: 60 if t == "FIFA World Cup" else 50 if any(x in t for x in ("Euro","Copa Am","African Cup","Asian Cup","Gold Cup")) and "qual" not in t else 40 if "qual" in t or "Nations" in t else 20 if t == "Friendly" else 30
    n = {}
    for h, a, hs, as_, t, ne in zip(d.home_team, d.away_team, d.home_score, d.away_score, d.tournament, d.neutral):
        rh, ra = R.get(h,1500), R.get(a,1500); x = rh-ra+(0 if ne else 80); dif.append(x); E = 1/(1+10**(-x/400)); m = abs(hs-as_); G = 1 if m<=1 else 1.5 if m==2 else (11+m)/8; k = Kf(t)*G*((1 if hs>as_ else .5 if hs==as_ else 0)-E); R[h]=rh+k; R[a]=ra-k; n[h]=n.get(h,0)+1; n[a]=n.get(a,0)+1
    d["x"] = np.array(dif)/400; tr = d[(d.date>="2002")&(d.date<"2018")]; te = d[d.date>="2018"]
    def fitp(y, x):
        b = np.array([np.log(y.mean()),0.]); X = np.c_[np.ones(len(x)),x]
        for _ in range(20): m=np.exp(X@b); b -= np.linalg.solve((X.T*m)@X, X.T@(m-y))
        return b
    bh, ba = fitp(tr.home_score.values, tr.x.values), fitp(tr.away_score.values, tr.x.values); P,_,_ = markets(matrix(np.exp(bh[0]+bh[1]*te.x.clip(-1.8,1.8).values), np.exp(ba[0]+ba[1]*te.x.clip(-1.8,1.8).values), -.06)); y = np.where(te.home_score>te.away_score,0,np.where(te.home_score==te.away_score,1,2)); yt = np.where(tr.home_score>tr.away_score,0,np.where(tr.home_score==tr.away_score,1,2))
    act = set(d[d.date>="2024"].home_team)|set(d[d.date>="2024"].away_team); rk = sorted([(k,round(v,1)) for k,v in R.items() if k in act and n[k]>60], key=lambda z:-z[1])[:140]
    return {"asof": str(d.date.max().date()), "bh": bh.tolist(), "ba": ba.tolist(), "rho": -.06, "adv": 80, "elo": rk}, {"n": len(te), "periodo": "2018–2026", "modelo": round(multi_logloss(P,y),4), "base": round(multi_logloss(np.tile(np.bincount(yt,minlength=3)/len(yt),(len(y),1)),y),4), "cal": calibration(P.ravel(), np.eye(3)[y].ravel())}
