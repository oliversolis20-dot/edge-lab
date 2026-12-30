/* EDGE LAB · motor cuantitativo. Sin dependencias; corre en el navegador y en Node (pruebas). */
(function (root, make) { const E = make(); if (typeof module === "object" && module.exports) module.exports = E; else root.Engine = E; })(typeof self !== "undefined" ? self : this, function () {
"use strict";
const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), sum = a => a.reduce((s, x) => s + x, 0);

/* ---------- momios ---------- */
const a2d = a => a > 0 ? 1 + a / 100 : 1 + 100 / Math.abs(a);
const d2a = d => d >= 2 ? Math.round((d - 1) * 100) : Math.round(-100 / (d - 1));
/** Acepta "+150", "-110", "1.91", "2,10". Devuelve decimal o null. */
function parseOdds(s) {
  if (typeof s === "number") return s > 1 && s < 100 ? s : Math.abs(s) >= 100 ? a2d(s) : null;
  const t = String(s || "").trim().replace(",", ".").replace("−", "-"); if (!/^[+-]?\d+(\.\d+)?$/.test(t)) return null;
  const v = parseFloat(t); if (/^[+-]/.test(t)) return Math.abs(v) >= 100 ? a2d(v) : null;
  return v >= 100 ? a2d(v) : v > 1 ? v : null;
}
const implied = d => 1 / d;
const devigProp = odds => { const p = odds.map(implied), s = sum(p); return p.map(x => x / s); };
function devigPower(odds) {
  const p = odds.map(implied); let lo = .4, hi = 4;
  for (let i = 0; i < 60; i++) { const k = (lo + hi) / 2; sum(p.map(x => x ** k)) > 1 ? lo = k : hi = k; }
  const q = p.map(x => x ** ((lo + hi) / 2)), s = sum(q); return q.map(x => x / s);
}
const devig = (odds, m) => m === "prop" ? devigProp(odds) : devigPower(odds);
const margin = odds => sum(odds.map(implied)) - 1;

/* ---------- valor ---------- */
const ev = (p, d) => p * d - 1;
/** EV con devolución: win/push son probabilidades; loss = resto. */
const evPush = (win, push, d) => win * (d - 1) - (1 - win - push);
/** Informe completo para una selección binaria. */
function value({ p, odds, others = [], method = "prop" }) {
  const all = [odds, ...others], q = others.length ? devig(all, method)[0] : null;
  return { implied: implied(odds), fair_q: q, p, fair: 1 / p, ev: ev(p, odds), edge: q == null ? null : p - q };
}
/** Momio mínimo para alcanzar un EV objetivo, con push. */
const minOdds = (win, push, target = 0) => win > 0 ? 1 + (target + 1 - win - push) / win : Infinity;

/* ---------- distribuciones ---------- */
function erf(x) { const t = 1 / (1 + .5 * Math.abs(x)); const r = t * Math.exp(-x * x - 1.26551223 + t * (1.00002368 + t * (.37409196 + t * (.09678418 + t * (-.18628806 + t * (.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-.82215223 + t * .17087277))))))))); return x >= 0 ? 1 - r : r - 1; }
const ncdf = (x, m = 0, s = 1) => .5 * (1 + erf((x - m) / (s * Math.SQRT2)));
const npdf = (x, m = 0, s = 1) => Math.exp(-.5 * ((x - m) / s) ** 2) / (s * 2.5066282746310002);
const logit = p => Math.log(clamp(p, 1e-6, 1 - 1e-6) / (1 - clamp(p, 1e-6, 1 - 1e-6))), sigmoid = x => 1 / (1 + Math.exp(-x));
const LG = [0]; const lfact = n => { for (let i = LG.length; i <= n; i++) LG[i] = LG[i - 1] + Math.log(i); return LG[n]; };
const pois = (k, l) => Math.exp(k * Math.log(l) - l - lfact(k));
function lgamma(z) { const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, .001208650973866179, -5.395239384953e-6]; let x = z, y = z, t = x + 5.5; t -= (x + .5) * Math.log(t); let s = 1.000000000190015; for (let j = 0; j < 6; j++) s += c[j] / ++y; return -t + Math.log(2.5066282746310005 * s / x); }
/** Binomial negativa por media y varianza (cae a Poisson si no hay sobredispersión). */
function nbpmf(k, mu, v) { if (v <= mu * 1.02) v = mu * 1.02 + 1e-6; const p = mu / v, r = mu * p / (1 - p); return Math.exp(lgamma(k + r) - lgamma(r) - lfact(k) + r * Math.log(p) + k * Math.log(1 - p)); }
function countDist(mu, v, max) { const n = max || Math.ceil(mu + 8 * Math.sqrt(Math.max(v, mu)) + 8), a = []; let s = 0; for (let k = 0; k <= n; k++) { a[k] = nbpmf(k, mu, v); s += a[k]; } return a.map(x => x / s); }
const quantile = (dist, q, off = 0) => { let c = 0; for (let i = 0; i < dist.length; i++) { c += dist[i]; if (c >= q) return i + off; } return dist.length - 1 + off; };

/* PMF entera sobre [-R, R] (margen) */
const R = 70;
function marginPmf(mu, s, kw, noTie) { const a = new Float64Array(2 * R + 1); let t = 0; for (let k = -R; k <= R; k++) { const w = kw ? (kw[Math.abs(k)] ?? 1) : 1; const v = noTie && k === 0 ? 0 : npdf(k, mu, s) * w; a[k + R] = v; t += v; } for (let i = 0; i < a.length; i++) a[i] /= t; return a; }
function totalPmf(mu, s, max = 320) { const a = new Float64Array(max + 1); let t = 0; for (let k = 0; k <= max; k++) { a[k] = npdf(k, mu, s); t += a[k]; } for (let k = 0; k <= max; k++) a[k] /= t; return a; }

/** Liquida una PMF contra una línea (admite cuartos asiáticos). f(k) = resultado de la selección antes de la línea.
 *  Devuelve {win, push, loss, half} con medias apuestas repartidas, y ev(d). */
function settle(pmf, off, line, sign = 1) {
  const q = Math.abs(line * 4 % 2) === 1, lines = q ? [line - .25, line + .25] : [line]; let win = 0, push = 0, loss = 0;
  for (const L of lines) for (let i = 0; i < pmf.length; i++) { const x = sign * (i - off) + L; const w = pmf[i] / lines.length; if (x > 1e-9) win += w; else if (x < -1e-9) loss += w; else push += w; }
  return { win, push, loss, ev: d => win * (d - 1) - loss };
}
const sideFromMargin = (pmf, sel, line) => settle(pmf, R, line, sel === "h" ? 1 : -1);
const sideFromTotal = (pmf, sel, line, off = 0) => settle(pmf, off, sel === "o" ? -line : line, sel === "o" ? 1 : -1);

/* bisección genérica: f creciente */
function solve(f, target, lo, hi) { for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; f(m) < target ? lo = m : hi = m; } return (lo + hi) / 2; }

/* ---------- fútbol ---------- */
const K = 11;
function dcMatrix(l, m, rho) { const M = []; let t = 0; for (let i = 0; i < K; i++) { M[i] = []; for (let j = 0; j < K; j++) { let p = pois(i, l) * pois(j, m); if (i === 0 && j === 0) p *= 1 - l * m * rho; else if (i === 0 && j === 1) p *= 1 + l * rho; else if (i === 1 && j === 0) p *= 1 + m * rho; else if (i === 1 && j === 1) p *= 1 - rho; M[i][j] = Math.max(0, p); t += M[i][j]; } } for (const r of M) for (let j = 0; j < K; j++) r[j] /= t; return M; }
const mSum = (M, f) => { let s = 0; for (let i = 0; i < K; i++) for (let j = 0; j < K; j++) if (f(i, j)) s += M[i][j]; return s; };
const mMargin = M => { const a = new Float64Array(2 * R + 1); for (let i = 0; i < K; i++) for (let j = 0; j < K; j++) a[i - j + R] += M[i][j]; return a; };
const mTotal = M => { const a = new Float64Array(2 * K); for (let i = 0; i < K; i++) for (let j = 0; j < K; j++) a[i + j] += M[i][j]; return a; };
const x12 = M => [mSum(M, (i, j) => i > j), mSum(M, (i, j) => i === j), mSum(M, (i, j) => i < j)];
/** Encuentra (λ, μ) que reproducen las probabilidades de mercado 1X2 y, si hay, over. */
function impliedGoals(q, over, line, rho = -.06) {
  let best = null; const err = (l, m) => { const M = dcMatrix(l, m, rho), p = x12(M); let e = (p[0] - q[0]) ** 2 + (p[2] - q[2]) ** 2 + .5 * (p[1] - q[1]) ** 2; if (over != null) { const t = sideFromTotal(mTotal(M), "o", line); e += 1.5 * (t.win / (t.win + t.loss) - over) ** 2; } return e; };
  let l = 1.4, m = 1.2, st = .5, e = err(l, m);
  while (st > .0008) { let mv = false; for (const [a, b] of [[st, 0], [-st, 0], [0, st], [0, -st], [st, st], [-st, -st], [st, -st], [-st, st]]) { const x = clamp(l + a, .08, 6), y = clamp(m + b, .08, 6), z = err(x, y); if (z < e) { e = z; l = x; m = y; mv = true; break; } } if (!mv) st /= 2; }
  best = { l, m, err: Math.sqrt(e) }; return best;
}

/* ---------- Monte Carlo ---------- */
function rng(seed) { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
const cdfOf = pmf => { const c = new Float64Array(pmf.length); let s = 0; for (let i = 0; i < pmf.length; i++) c[i] = s += pmf[i]; return c; };
const draw = (c, u) => { let lo = 0, hi = c.length - 1; while (lo < hi) { const m = lo + hi >> 1; c[m] < u ? lo = m + 1 : hi = m; } return lo; };
/** Simula n finales de un partido. Devuelve arreglos de puntos local/visita. */
function simulate(G, n, seed) {
  const r = rng(seed ?? hash(G.id)), H = new Int16Array(n), A = new Int16Array(n);
  if (G.sport === "soccer") { const f = []; for (let i = 0; i < K; i++) for (let j = 0; j < K; j++) f.push(G.M[i][j]); const c = cdfOf(f); for (let s = 0; s < n; s++) { const x = draw(c, r() * c[c.length - 1]); H[s] = x / K | 0; A[s] = x % K; } }
  else { const cm = cdfOf(G.pm), ct = cdfOf(G.pt); for (let s = 0; s < n; s++) { const m = draw(cm, r() * cm[cm.length - 1]) - R; let t = draw(ct, r() * ct[ct.length - 1]); if ((t - m) % 2) t += r() < .5 ? 1 : -1; t = Math.max(t, Math.abs(m)); H[s] = (t + m) / 2; A[s] = (t - m) / 2; } }
  return { H, A, n };
}
/** Resultado de una pata sobre un marcador: 1 gana, 0 pierde, .5 nulo; cuartos → fracción de retorno aparte. */
function grade(leg, h, a) {
  const { mk, sel, ln } = leg, m = h - a, t = h + a; const cmp = x => x > 1e-9 ? 1 : x < -1e-9 ? 0 : .5;
  switch (mk) {
    case "ml": return sel === "h" ? cmp(m) : cmp(-m);
    case "1x2": return +(sel === "h" ? m > 0 : sel === "a" ? m < 0 : m === 0);
    case "dc": return +(sel === "1x" ? m >= 0 : sel === "x2" ? m <= 0 : m !== 0);
    case "dnb": return sel === "h" ? cmp(m) : cmp(-m);
    case "sp": return cmp((sel === "h" ? m : -m) + ln);
    case "tot": return cmp(sel === "o" ? t - ln : ln - t);
    case "tth": return cmp(sel === "o" ? h - ln : ln - h);
    case "tta": return cmp(sel === "o" ? a - ln : ln - a);
    case "btts": return +((h > 0 && a > 0) === (sel === "y"));
    case "cs": return h + "-" + a === sel ? 1 : 0;
    case "cs0h": return +((a === 0) === (sel === "y"));
    case "cs0a": return +((h === 0) === (sel === "y"));
  } return null;
}
/** Probabilidad de una pata por conteo exacto (PMF/matriz), con push. */
function legProb(G, leg) {
  const { mk, sel, ln } = leg;
  if (G.sport === "soccer") {
    const M = G.M, S = f => { const w = mSum(M, f); return { win: w, push: 0, loss: 1 - w }; };
    if (["1x2", "dc", "btts", "cs", "cs0h", "cs0a"].includes(mk)) return S((i, j) => grade(leg, i, j) === 1);
    if (mk === "ml" || mk === "dnb") return sideFromMargin(mMargin(M), sel, 0);
    if (mk === "sp") return sideFromMargin(mMargin(M), sel, ln);
    if (mk === "tot") return sideFromTotal(mTotal(M), sel, ln);
    if (mk === "tth" || mk === "tta") { const v = new Float64Array(K); for (let i = 0; i < K; i++) for (let j = 0; j < K; j++) v[mk === "tth" ? i : j] += M[i][j]; return sideFromTotal(v, sel, ln); }
    if (mk === "ht05") { const p = 1 - Math.exp(-(G.l + G.m) * G.ht), w = sel === "o" ? p : 1 - p; return { win: w, push: 0, loss: 1 - w }; }
    return null;
  }
  if (mk === "ml" || mk === "dnb") return sideFromMargin(G.pm, sel, 0);
  if (mk === "sp") return sideFromMargin(G.pm, sel, ln);
  if (mk === "tot") return sideFromTotal(G.pt, sel, ln);
  if (mk === "tth" || mk === "tta") { const mu = (G.mt + (mk === "tth" ? G.mm : -G.mm)) / 2, s = Math.sqrt(G.sm ** 2 + G.st ** 2) / 2; return sideFromTotal(totalPmf(mu, s), sel, ln); }
  return null;
}
/** Parlay: patas de un mismo partido se simulan juntas; entre partidos distintos se asume independencia (y se declara). */
function parlay(legs, n = 50000) {
  const groups = {}; const notes = []; for (const l of legs) (groups[l.gid] = groups[l.gid] || []).push(l);
  let win = 1, retAll = 1, indep = 1, unknown = false; const parts = [];
  for (const l of legs) { l.pr = l.pr || (l.G ? legProb(l.G, l) : { win: l.p, push: 0, loss: 1 - l.p }); indep *= l.pr.win; }
  for (const [gid, ls] of Object.entries(groups)) {
    const sim = ls.filter(l => l.G && grade(l, 1, 0) !== null), rest = ls.filter(l => !sim.includes(l)); let w, e;
    if (sim.length > 1) { const S = simulate(ls[0].G, n, hash(gid + n)); let c = 0, r = 0; for (let i = 0; i < n; i++) { let ok = 1, pay = 1; for (const l of sim) { const g = grade(l, S.H[i], S.A[i]); if (g === 0) { ok = 0; pay = 0; break; } if (g === .5) ok = 0; else pay *= l.odds; } c += ok; r += pay; } w = c / n; e = r / n; notes.push({ t: "sim", gid, n, legs: sim.length, joint: w, prod: sim.reduce((s, l) => s * l.pr.win, 1) }); }
    else if (sim.length) { w = sim[0].pr.win; e = w * sim[0].odds + sim[0].pr.push; } else { w = 1; e = 1; }
    if (rest.length) { if (rest.length + sim.length > 1) { unknown = true; notes.push({ t: "unk", gid }); } for (const l of rest) { w *= l.pr.win; e *= l.pr.win * l.odds + l.pr.push; } }
    win *= w; retAll *= e; parts.push({ gid, w, e });
  }
  const odds = legs.reduce((s, l) => s * l.odds, 1);
  return { odds, p: win, indep, ev: retAll - 1, loss: 1 - win, unknown, notes, parts };
}

/* ---------- bankroll ---------- */
const kelly = (p, d) => Math.max(0, (p * d - 1) / (d - 1));
function stake({ p, odds, bank, frac = .25, cap = .02 }) { const f = kelly(p, odds), s = Math.min(f * frac, cap); return { full: f, used: s, amount: bank * s, capped: f * frac > cap }; }
function profit(b) { if (b.status === "won") return b.stake * (b.odds - 1); if (b.status === "lost") return -b.stake; if (b.status === "halfwon") return b.stake * (b.odds - 1) / 2; if (b.status === "halflost") return -b.stake / 2; return 0; }
function ledger(bets, initial) {
  const done = bets.filter(b => b.status !== "open").sort((a, b) => (a.settled || a.date) < (b.settled || b.date) ? -1 : 1), open = bets.filter(b => b.status === "open");
  let eq = initial, peak = initial, dd = 0, streak = 0, best = 0, worst = 0, staked = 0, gain = 0, loss = 0, w = 0, l = 0; const curve = [{ x: null, y: initial }], by = { sport: {}, market: {}, month: {} };
  for (const b of done) {
    const p = profit(b); eq += p; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); staked += b.stake; if (p > 0) { gain += p; w++; streak = streak > 0 ? streak + 1 : 1; } else if (p < 0) { loss -= p; l++; streak = streak < 0 ? streak - 1 : -1; } best = Math.max(best, streak); worst = Math.min(worst, streak);
    curve.push({ x: b.settled || b.date, y: eq, b }); for (const [k, v] of [["sport", b.sport || "Otro"], ["market", b.market || "Otro"], ["month", (b.settled || b.date).slice(0, 7)]]) { const o = by[k][v] = by[k][v] || { n: 0, staked: 0, pnl: 0, w: 0 }; o.n++; o.staked += b.stake; o.pnl += p; if (p > 0) o.w++; }
  }
  const clv = done.concat(open).filter(b => b.close > 1).map(b => b.odds / b.close - 1);
  return { initial, current: eq, pnl: eq - initial, staked, gain, loss, roi: initial ? (eq - initial) / initial : 0, yield: staked ? (eq - initial) / staked : null, hit: w + l ? w / (w + l) : null, w, l, n: done.length, dd, ddp: peak ? dd / peak : 0, best, worst, streak, exposure: sum(open.map(b => b.stake)), open: open.length, curve, by, clv: clv.length ? sum(clv) / clv.length : null, clvn: clv.length };
}
function lossesSince(bets, iso) { return -sum(bets.filter(b => b.status !== "open" && (b.settled || b.date) >= iso).map(profit).filter(x => x < 0)) || 0; }

/* ---------- en vivo ---------- */
/** Baloncesto/NFL: el margen restante escala con la fracción de tiempo; el margen actual se suma. */
function liveUS({ mm, sm, mt, st, h, a, left }) { const f = clamp(left, 0, 1), mu = h - a + mm * f, s = Math.max(.35, sm * Math.sqrt(f)), tot = h + a + mt * f; return { p: f === 0 ? (h > a ? 1 : h < a ? 0 : .5) : 1 - ncdf(0, mu, s), margin: mu, total: tot, s, ts: st * Math.sqrt(f), H: (tot + mu) / 2, A: (tot - mu) / 2 }; }
/** Fútbol: Poisson de lo que resta, con ligera aceleración de goles en la segunda parte. */
function liveSoccer({ l, m, h, a, min, redH = 0, redA = 0 }) {
  const share = t => t <= 45 ? .44 * t / 45 : .44 + .56 * Math.min(1, (t - 45) / 45), f = 1 - share(clamp(min, 0, 90)); const L = l * f * .68 ** redH * 1.25 ** redA, Mm = m * f * .68 ** redA * 1.25 ** redH; let w = 0, d = 0, v = 0; const sc = {};
  for (let i = 0; i < 9; i++) for (let j = 0; j < 9; j++) { const p = pois(i, Math.max(L, 1e-9)) * pois(j, Math.max(Mm, 1e-9)), x = h + i, y = a + j; x > y ? w += p : x === y ? d += p : v += p; sc[x + "-" + y] = (sc[x + "-" + y] || 0) + p; }
  const none = Math.exp(-(L + Mm)); return { p: [w, d, v], L, M: Mm, next: [(1 - none) * L / (L + Mm || 1), none, (1 - none) * Mm / (L + Mm || 1)], exp: [h + L, a + Mm], top: Object.entries(sc).sort((x, y) => y[1] - x[1]).slice(0, 5) };
}
return { a2d, d2a, parseOdds, implied, devig, devigProp, devigPower, margin, ev, evPush, value, minOdds, ncdf, npdf, logit, sigmoid, pois, nbpmf, countDist, quantile, R, K, marginPmf, totalPmf, settle, sideFromMargin, sideFromTotal, solve, dcMatrix, mSum, mMargin, mTotal, x12, impliedGoals, rng, hash, simulate, grade, legProb, parlay, kelly, stake, profit, ledger, lossesSince, liveUS, liveSoccer, clamp, sum };
});
