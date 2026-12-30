"""Utilidades compartidas: métricas, des-margen, regresión ridge ponderada y simulación de ROI."""
from __future__ import annotations
import json, math
from pathlib import Path
import numpy as np

EPS = 1e-6

def american_to_decimal(a):
    a = np.asarray(a, float)
    return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))

def devig(odds):
    """Probabilidad sin margen, método proporcional (la fórmula pedida en la especificación)."""
    p = 1 / np.asarray(odds, float)
    return p / p.sum(axis=-1, keepdims=True)

def logit(p):
    p = np.clip(p, EPS, 1 - EPS); return np.log(p / (1 - p))

def sigmoid(x): return 1 / (1 + np.exp(-x))

def brier(p, y): return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))

def logloss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def multi_logloss(P, k):
    P = np.clip(np.asarray(P, float), EPS, 1); return float(-np.mean(np.log(P[np.arange(len(k)), k])))

def multi_brier(P, k):
    Y = np.eye(P.shape[1])[k]; return float(np.mean(((P - Y) ** 2).sum(1)))

def calibration(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float); out = []
    edges = np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        n = int(m.sum())
        if n >= 20:
            out.append({"p": round(float(p[m].mean()), 4), "obs": round(float(y[m].mean()), 4), "n": n})
    return out

def ece(p, y, bins=10):
    c = calibration(p, y, bins); n = sum(b["n"] for b in c) or 1
    return round(sum(abs(b["p"] - b["obs"]) * b["n"] for b in c) / n, 4)

def roi_summary(profit, seed=7, n_boot=2000):
    """ROI plano a 1 unidad con IC95 % por bootstrap, drawdown y curva acumulada."""
    r = np.asarray(profit, float)
    if len(r) == 0: return {"n": 0, "roi": None, "ci": None, "hit": None, "drawdown": None, "curve": []}
    rng = np.random.default_rng(seed)
    b = np.array([r[rng.integers(0, len(r), len(r))].mean() for _ in range(n_boot if len(r) < 20000 else 300)])
    cum = np.cumsum(r); dd = float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max())
    idx = np.unique(np.linspace(0, len(cum) - 1, min(80, len(cum))).astype(int))
    return {"n": int(len(r)), "roi": round(float(r.mean()), 4), "ci": [round(float(np.quantile(b, .025)), 4), round(float(np.quantile(b, .975)), 4)],
            "hit": round(float((r > 0).sum() / max(1, (r != 0).sum())), 4), "units": round(float(cum[-1]), 1), "drawdown": round(dd, 1),
            "curve": [round(float(x), 1) for x in cum[idx]]}

def fit_logistic(X, y, l2=1.0, iters=40):
    """Regresión logística por Newton (con intercepto)."""
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1]); R = np.eye(len(w)) * l2; R[0, 0] = 0
    for _ in range(iters):
        p = sigmoid(X @ w); g = X.T @ (p - y) + R @ w; H = (X * (p * (1 - p))[:, None]).T @ X + R
        step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-8: break
    return w

def ridge(X, y, w, lam):
    """lam: vector de penalización por parámetro."""
    XtW = X.T * w
    return np.linalg.solve(XtW @ X + np.diag(lam), XtW @ y)

def dump(path, obj):
    def d(o):
        if isinstance(o, (np.floating,)): return None if np.isnan(o) else float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    def clean(o):
        if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)): return [clean(v) for v in o]
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)): return None
        return o
    Path(path).write_text(json.dumps(clean(json.loads(json.dumps(obj, default=d))), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
