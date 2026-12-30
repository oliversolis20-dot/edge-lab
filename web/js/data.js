/* EDGE LAB · datos: carga, almacenamiento, proveedores en vivo, predicciones y evaluación de precios. */
const DB = {}, E = window.Engine, TZ = "America/Mexico_City";
const Bus = (() => { const m = {}; return { on: (k, f) => (m[k] = m[k] || []).push(f), emit: (k, v) => (m[k] || []).forEach(f => f(v)) }; })();

/* ---------- almacenamiento: base de datos del artefacto o localStorage ---------- */
const Store = (() => {
  const mem = {}; let col = null, kind = "local"; const LS = "edgelab:v1";
  const saveLS = () => { try { localStorage.setItem(LS, JSON.stringify(mem)); } catch { kind = "memoria"; } };
  const loadLS = () => { try { Object.assign(mem, JSON.parse(localStorage.getItem(LS) || "{}")); } catch { kind = "memoria"; } };
  async function init() {
    loadLS();
    if (!window.claude?.use) return;
    try {
      const T = p => Promise.race([p, new Promise(r => setTimeout(() => r(null), 12000))]);
      const [db, user] = await Promise.all([T(claude.use("db")), T(claude.use("user"))]); if (!db || !user) return;
      const id = await user.id(); if (!id) return; col = db.collection("data/users/" + id); const local = { ...mem };
      const s = await T(col.get()); if (!s) { col = null; return; }
      if (!s.metadata?.fromCache) for (const k of Object.keys(mem)) if (!s.docs.some(d => d.id === k)) { if (!local[k]?._pending) delete mem[k]; }
      s.docs.forEach(d => { mem[d.id] = structuredClone(d.data()); }); kind = "nube"; saveLS();
      for (const [k, v] of Object.entries(local)) if (v?._pending) await push(k, v);
      Bus.emit("store");
    } catch (e) { console.warn("db", e); col = null; }
  }
  const q = {}; async function push(id, v) { if (!col) return; q[id] = (q[id] || Promise.resolve()).then(async () => { try { const c = structuredClone(v); delete c._pending; await col.doc(id).set(c); delete mem[id]?._pending; saveLS(); } catch (e) { console.warn("sync", e); } }); return q[id]; }
  return {
    init, get kind() { return kind; }, get: (id, d) => mem[id] ?? d, list: pre => Object.entries(mem).filter(([k]) => k.startsWith(pre + "_")).map(([id, v]) => ({ id, ...v })),
    put(id, v) { mem[id] = { ...v, _pending: true }; delete mem[id].id; saveLS(); push(id, mem[id]); Bus.emit("store", id); }, del(id) { delete mem[id]; saveLS(); if (col) col.doc(id).delete().catch(() => {}); Bus.emit("store", id); },
    all: () => structuredClone(mem), restore(o) { for (const [k, v] of Object.entries(o)) if (/^(cfg|bet|odd|pred|sim|note)/.test(k) && v && typeof v === "object") this.put(k, v); }
  };
})();
const uid = p => p + "_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const DEF = { odds: "am", evMin: 3, edgeMin: 2, maxAge: 24, needValid: true, blockCritical: true, method: "blend", sims: 20000, exper: false, bank: 5000, kelly: .25, cap: 2, unit: 1, limD: 500, limW: 1500, limM: 4000, limX: 1500, favs: [], alerts: { odds: true, opp: true, inj: true, prob: false, ev: true, start: true, limit: true, oddsPct: 5, startMin: 30 }, ledger: "real", backend: "" };
const Cfg = { get all() { return { ...DEF, ...Store.get("cfg", {}), alerts: { ...DEF.alerts, ...(Store.get("cfg", {}).alerts || {}) } }; }, set(p) { const c = { ...Store.get("cfg", {}), ...p }; delete c._pending; Store.put("cfg", c); Pred.clear(); } };

/* ---------- fechas ---------- */
const dkey = d => new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(d));
const today = () => dkey(Date.now()); const addDays = (k, n) => { const d = new Date(k + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const mxToUtc = s => new Date(s + ":00-06:00").toISOString();

/* ---------- estado de fuentes ---------- */
const Sources = { live: {}, set(id, st, msg) { this.live[id] = { st, msg, at: new Date().toISOString() }; Bus.emit("sources"); } };
const SRC = id => DB.snapshot.sources.find(s => s.id === id) || { n: id, url: "" };

/* ---------- carga ---------- */
async function loadAll(onP) {
  const files = ["snapshot", "nfl", "nba", "nba_players", "soccer", "fixtures", "backtest"]; let n = 0;
  await Promise.all(files.map(async f => { const r = await fetch("data/" + f + ".json", { cache: "no-cache" }); if (!r.ok) throw new Error("No se pudo leer " + f); DB[f] = await r.json(); onP(++n / files.length); }));
  buildGames();
}
let _log; const loadLog = () => _log = _log || fetch("data/nba_log.json").then(r => r.json()).then(j => DB.log = j);
const LGN = { nba: "NBA", nfl: "NFL", E0: "Premier League", SP1: "LaLiga", I1: "Serie A", D1: "Bundesliga", F1: "Ligue 1", MX: "Liga MX" };
const Games = { list: [], map: {} };
const NFLC = { ARI: "#97233F", ATL: "#A71930", BAL: "#4b3a9c", BUF: "#1c4fa8", CAR: "#0085CA", CHI: "#c83803", CIN: "#FB4F14", CLE: "#a0522d", DAL: "#5b7fb5", DEN: "#FB4F14", DET: "#0076B6", GB: "#3c6b52", HOU: "#A71930", IND: "#2a62b0", JAX: "#12808f", KC: "#E31837", LA: "#2f62c9", LAC: "#0080C6", LV: "#8b9196", MIA: "#008E97", MIN: "#6a3fa0", NE: "#4568a8", NO: "#b29b63", NYG: "#2f4fb0", NYJ: "#1f7a55", PHI: "#1d6a72", PIT: "#d9a200", SEA: "#5a9a2f", SF: "#AA0000", TB: "#D50A0A", TEN: "#4B92DB", WAS: "#8a3434" };
/* nombres completos para mostrar; la clave interna sigue siendo la del conjunto de datos */
const DISP = { "Man United": "Manchester United", "Man City": "Manchester City", "Nott'm Forest": "Nottingham Forest", "Ath Madrid": "Atlético de Madrid", "Ath Bilbao": "Athletic Club", Sociedad: "Real Sociedad", Vallecano: "Rayo Vallecano", Espanol: "Espanyol", Alaves: "Alavés", "La Coruna": "Deportivo", Santander: "Racing", "Paris SG": "PSG", "Ein Frankfurt": "Eintracht Frankfurt", "M'gladbach": "Gladbach", "FC Koln": "Colonia", "Bayern Munich": "Bayern Múnich", Hamburg: "Hamburgo", "St Etienne": "Saint-Étienne", Malaga: "Málaga" };
const teamName = (g, s) => g.sport === "nba" ? DB.nba.teams[g[s]]?.n || g[s] : g.sport === "nfl" ? DB.nfl.teams[g[s]]?.n || g[s] : DISP[g[s]] || g[s];
const teamShort = (g, s) => g.sport === "soccer" ? DISP[g[s]] || g[s] : g.sport === "nba" ? (DB.nba.teams[g[s]]?.n || g[s]).split(" ").slice(-1)[0] : (DB.nfl.teams[g[s]]?.n || g[s]).split(" ").slice(-1)[0];
const teamColor = (g, s) => { if (g.sport === "nba") return DB.nba.teams[g[s]]?.c || "#555"; if (g.sport === "nfl") return NFLC[g[s]] || "#555"; return `hsl(${E.hash(g[s]) % 360} 45% 38%)`; };
const ABB = { "Man United": "MUN", "Man City": "MCI", "West Ham": "WHU", "Aston Villa": "AVL", "Crystal Palace": "CRY", "Real Madrid": "RMA", Sociedad: "RSO", "Ath Madrid": "ATM", "Ath Bilbao": "ATH", Milan: "MIL", "M'gladbach": "BMG", "Ein Frankfurt": "SGE", "Bayern Munich": "FCB", "RB Leipzig": "RBL", "Union Berlin": "UNB", "Werder Bremen": "SVW", "FC Koln": "KOE", "Paris SG": "PSG", "Paris FC": "PFC", Atlante: "ATE", Atlas: "ATS", "Atlético de San Luis": "ASL", "Pumas UNAM": "PUM", "FC Juárez": "JUA", "Cruz Azul": "CAZ" };
const abbr = (g, s) => g.sport === "soccer" ? ABB[g[s]] || g[s].replace(/^(FC|Atlético de|Club)\s+/i, "").replace(/[^A-Za-zÁÉÍÓÚáéíóúñ ]/g, "").slice(0, 3).toUpperCase() : g[s];
function buildGames() {
  const L = [], fin = DB.snapshot.nba_finals.rows;
  for (const g of DB.nba.games) { const f = fin[g.espn]; L.push({ id: g.id, sport: "nba", lg: "nba", utc: g.raw, h: g.h, a: g.a, hs: g.hs ?? f?.[0] ?? null, as: g.as ?? f?.[1] ?? null, st0: g.st, venue: [g.venue, g.city].filter(Boolean).join(", "), espn: g.espn, src: f && g.hs == null ? "espn-sb" : "hoopr" }); }
  for (const g of DB.nfl.games) L.push({ id: g.id, sport: "nfl", lg: "nfl", utc: g.utc, h: g.h, a: g.a, hs: g.hs, as: g.as, venue: g.venue, espn: g.espn, src: "nflverse", nfl: g, round: g.type === "REG" ? "Semana " + g.wk : { WC: "Comodines", DIV: "Divisional", CON: "Final de conferencia", SB: "Super Bowl" }[g.type] || g.type });
  for (const [lg, rows] of Object.entries(DB.fixtures)) { const res = {}; for (const r of DB.soccer.leagues[lg].res) res[r[1] + "|" + r[2]] = r; for (const [u, h, a, rd, x, y, t] of rows) { const r = res[h + "|" + a], d = r ? r[0] : u.slice(0, 10); L.push({ id: `${lg}|${d}|${h}|${a}`, sport: "soccer", lg, utc: r && r[0] !== u.slice(0, 10) ? r[0] + "T15:00Z" : u, h, a, hs: r?.[3] ?? x, as: r?.[4] ?? y, src: r ? "fd" : "openfb", round: "Jornada " + rd, noTime: !t || (r && r[0] !== u.slice(0, 10)) }); } }
  for (const f of DB.snapshot.ligamx.fixtures) L.push({ id: `MX|${f.local.slice(0, 10)}|${f.h}|${f.a}`, sport: "soccer", lg: "MX", utc: mxToUtc(f.local), h: f.h, a: f.a, hs: null, as: null, venue: f.venue, src: "espn-mx", round: "Clausura 2027" });
  Games.list = L.sort((a, b) => a.utc < b.utc ? -1 : 1); Games.map = Object.fromEntries(L.map(g => [g.id, g])); L.forEach(g => g.day = dkey(g.utc)); _prev = null;
}
function status(g) {
  if (g.live) return g.live; const now = Date.now(), t = Date.parse(g.utc);
  if (/POSTPONED/.test(g.st0)) return { k: "ppd", t: "Aplazado" }; if (/CANCEL/.test(g.st0)) return { k: "ppd", t: "Cancelado" }; if (/SUSPEND|DELAY/.test(g.st0)) return { k: "ppd", t: "Suspendido" };
  if (g.hs != null) return { k: "final", t: "Final" }; if (now > t + 3.4 * 36e5) return { k: "unk", t: "Resultado sin capturar" }; if (now >= t) return { k: "play", t: "En juego, sin datos en vivo" }; return { k: "pre", t: "Programado" };
}
/* descanso y back-to-back desde el calendario */
let _prev = null;
function restDays(g, s) { if (!_prev) { _prev = {}; const last = {}; for (const x of Games.list) { if (x.sport !== "nba") continue; for (const z of ["h", "a"]) { _prev[x.id + z] = last[x[z]]; last[x[z]] = x.day; } } } const p = _prev[g.id + s]; return p ? Math.round((Date.parse(g.day) - Date.parse(p)) / 864e5) : null; }

/* ---------- momios ---------- */
/** Una misma casa llega con grafías distintas ("Draft Kings", "DraftKings", "bet 365"): sin esto contaría como dos referencias. */
const BOOK = { draftkings: "DraftKings", fanduel: "FanDuel", betmgm: "BetMGM", caesars: "Caesars", caesarssportsbook: "Caesars", bet365: "Bet365", espnbet: "ESPN BET", pinnacle: "Pinnacle", betfair: "Betfair", caliente: "Caliente", calientemx: "Caliente", calienteviaespnmx: "Caliente", playdoit: "Playdoit", codere: "Codere", betano: "Betano", betway: "Betway" };
const bookName = b => BOOK[String(b).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "")] || String(b).trim();
const Odds = {
  ver: 0, extra: [], _ix: null,
  all() { return DB.snapshot.odds.concat(this.extra, Store.list("odd").flatMap(o => o.rows || [])).map(o => { const b = bookName(o.b); return b === o.b ? o : { ...o, b }; }); },
  index() { if (this._ix) return this._ix; const ix = {}; for (const o of this.all()) (ix[o.g] = ix[o.g] || []).push(o); return this._ix = ix; },
  bump() { this._ix = null; this.ver++; Pred.clear(); }, hist: g => Odds.index()[g] || [],
  /** última lectura por casa/mercado/selección/línea; en líneas principales gana la lectura más reciente de esa casa */
  cur(g) { const m = {}; for (const o of this.hist(g)) { const k = [o.b, o.mk, o.sel, o.alt ? o.ln : ""].join("|"); if (!m[k] || m[k].at <= o.at) m[k] = o; } return Object.values(m); },
  add(rows) { Store.put(uid("odd"), { rows }); this.bump(); Bus.emit("odds"); }
};
Bus.on("store", id => { if (!id || String(id).startsWith("odd")) { Odds.bump(); } });

/* ---------- lesiones ---------- */
function injuries(sport, team) { const live = DB.liveInj?.[sport]; const S = live || DB.snapshot.injuries[sport]; if (!S) return { known: false, rows: [] }; return { known: S.teams.includes(team), at: S.at, src: S.src, rows: S.rows.filter(r => r.t === team && !["Active", "Probable"].includes(r.st)) }; }
/* motivo y fecha en español para lo que ESPN entrega en inglés */
const BODY = { foot: "pie", ankle: "tobillo", knee: "rodilla", hamstring: "isquiotibial", achilles: "tendón de Aquiles", back: "espalda", "lower back": "espalda baja", shoulder: "hombro", hip: "cadera", groin: "ingle", calf: "pantorrilla", concussion: "conmoción", illness: "enfermedad", wrist: "muñeca", hand: "mano", finger: "dedo", thumb: "pulgar", elbow: "codo", neck: "cuello", quadriceps: "cuádriceps", quad: "cuádriceps", thigh: "muslo", toe: "dedo del pie", rib: "costillas", ribs: "costillas", chest: "pecho", abdomen: "abdomen", oblique: "oblicuo", forearm: "antebrazo", arm: "brazo", leg: "pierna", "lower leg": "pierna", eye: "ojo", head: "cabeza", heel: "talón", shin: "espinilla", biceps: "bíceps", triceps: "tríceps", pectoral: "pectoral", rest: "descanso", personal: "motivo personal", undisclosed: "sin detalle", "not injury related": "motivo no deportivo", "coach's decision": "decisión técnica", suspension: "suspensión", conditioning: "condición física", tibia: "tibia", fibula: "peroné", nose: "nariz", face: "rostro", jaw: "mandíbula" };
const why = r => BODY[String(r.why || "").toLowerCase()] || BODY[String(r.why || "").toLowerCase().split(" - ")[0]] || r.why || "sin detalle", ret = r => /^\d{4}-\d\d-\d\d/.test(r.ret || "") ? fShort(r.ret.slice(0, 10) + "T18:00Z") : r.ret;
const playerByName = (n, t) => { const k = norm(n); return Object.entries(DB.nba_players.players).find(([, p]) => norm(p.n) === k && (!t || p.t === t)); };
const norm = s => String(s).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9 ]/g, "").replace(/\s+/g, " ").trim();
function availability(g) {
  const out = { known: true, critical: [], rows: [] }; if (g.sport === "soccer") return { known: false, critical: [], rows: [] };
  for (const s of ["h", "a"]) { const I = injuries(g.sport, g[s]); if (!I.known) out.known = false; for (const r of I.rows) { const p = g.sport === "nba" ? playerByName(r.p)?.[1] : null; const row = { ...r, side: s, avg: p?.avg, crit: r.st === "DTD" || r.st === "Q" || r.st === "D" ? (p ? p.avg.min >= 27 || p.usg >= 25 : /\(QB\)/.test(r.p)) : false }; out.rows.push(row); if (row.crit) out.critical.push(row); } }
  const w = r => g.sport === "nba" ? r.avg?.min || 0 : ({ QB: 100, WR: 60, RB: 58, TE: 50, OT: 40, DE: 38, LB: 36, CB: 35, S: 33 }[/\((\w+)\)$/.exec(r.p)?.[1]] || 20) + (r.st === "Out" || r.st === "IR" ? 1 : 3); out.rows.sort((a, b) => w(b) - w(a)); return out;
}

/* ---------- predicción ---------- */
const Pred = { c: {}, clear() { this.c = {}; } };
function rawModel(g) {
  if (g.sport === "nba") {
    const P = DB.nba.params, H = DB.nba.teams[g.h], A = DB.nba.teams[g.a]; if (!H || !A) return null; const bh = +(restDays(g, "h") === 1), ba = +(restDays(g, "a") === 1), pace = P.p0 + H.pace + A.pace;
    const eh = P.b0 + P.hca * .5 + P.b2b * bh + P.ob2b * ba + H.off + A.def, ea = P.b0 - P.hca * .5 + P.b2b * ba + P.ob2b * bh + A.off + H.def, ph = eh * pace / 100, pa = ea * pace / 100;
    return { ph, pa, mm: ph - pa, mt: ph + pa, pace, eh, ea, bh, ba, sm: P.sm, st: P.st, n: Math.min(H.s.n, A.s.n) };
  }
  if (g.sport === "nfl") {
    const P = DB.nfl.params, H = DB.nfl.teams[g.h], A = DB.nfl.teams[g.a]; if (!H || !A) return null; const N = g.nfl || { neutral: 0, rest: [7, 7] }, ph = P.mu + P.hfa * (1 - N.neutral) + H.off + A.def, pa = P.mu + A.off + H.def; const mm = P.c[0] * (ph - pa) + P.c[1] * E.clamp(N.rest[0] - N.rest[1], -7, 7), mt = P.ct[0] + P.ct[1] * (ph + pa);
    return { ph: (mt + mm) / 2, pa: (mt - mm) / 2, mm, mt, sm: P.sm, st: P.st, n: H.w + H.l + H.t };
  }
  if (g.lg === "MX") {
    const T = DB.snapshot.ligamx.table, h = T.find(x => x.n === g.h), a = T.find(x => x.n === g.a); if (!h || !a) return null; const avg = E.sum(T.map(x => x.gf)) / (T.length * 17), n0 = 10, f = (x, k) => (x[k] + n0 * avg) / (17 + n0) / avg, mx = DB.soccer.mx;
    return { l: mx.gh * f(h, "gf") * f(a, "gc"), m: mx.ga * f(a, "gf") * f(h, "gc"), rho: mx.rho, ht: .44, n: 17 };
  }
  if (g.lg === "INT") { const N = DB.soccer.national, e = Object.fromEntries(N.elo); if (!e[g.h] || !e[g.a]) return null; const x = E.clamp((e[g.h] - e[g.a] + (g.neutral ? 0 : N.adv)) / 400, -1.8, 1.8); return { l: Math.exp(N.bh[0] + N.bh[1] * x), m: Math.exp(N.ba[0] + N.ba[1] * x), rho: N.rho, ht: .44, n: 60 }; }
  const L = DB.soccer.leagues[g.lg], H = L?.teams[g.h], A = L?.teams[g.a]; if (!H || !A) return null;
  const S = {}; for (const k of ["corners", "tarjetas", "tiros", "tiros_puerta"]) { const b = L.sec[k]; S[k] = [Math.exp(b[0] + b[1] + H.sec[k][0] + A.sec[k][1]), Math.exp(b[0] + A.sec[k][0] + H.sec[k][1])]; }
  return { l: Math.exp(L.mu + L.home + H.att + A.def), m: Math.exp(L.mu + A.att + H.def), rho: L.rho, ht: L.ht, sec: S, n: Math.min(H.pj, A.pj) };
}
/** Consenso de mercado sin margen, opcionalmente dejando fuera la casa evaluada. */
function market(g, skip) {
  if (skip) skip = bookName(skip);
  const cur = Odds.cur(g.id).filter(o => !o.alt), by = {}; for (const o of cur) (by[o.b] = by[o.b] || {})[o.mk + o.sel] = o; const W = b => /pinnacle/i.test(b) ? 3 : 1; const acc = { ml: [], mu: [], tot: [], x: [], ov: [] }, books = new Set(); const US = g.sport !== "soccer", P = US ? DB[g.sport].params : null;
  for (const [b, m] of Object.entries(by)) {
    if (b === skip) continue; const w = W(b);
    if (US) {
      if (m.mlh && m.mla) { acc.ml.push([E.devigProp([m.mlh.od, m.mla.od])[0], w]); books.add(b); }
      if (m.sph && m.spa && Math.abs(m.sph.ln + m.spa.ln) < .01) { const p = E.devigProp([m.sph.od, m.spa.od])[0]; acc.mu.push([E.solve(x => { const r = E.sideFromMargin(E.marginPmf(x, P.s_res, P.kwm, g.sport === "nba"), "h", m.sph.ln); return r.win / (r.win + r.loss); }, p, -40, 40), w]); books.add(b); }
      if (m.toto && m.totu && m.toto.ln === m.totu.ln) { const p = E.devigProp([m.toto.od, m.totu.od])[0]; acc.tot.push([E.solve(x => { const r = E.sideFromTotal(E.totalPmf(x, P.s_tot), "o", m.toto.ln); return r.win / (r.win + r.loss); }, p, 10, 300), w]); books.add(b); }
    } else {
      if (m["1x2h"] && m["1x2d"] && m["1x2a"]) { acc.x.push([E.devigProp([m["1x2h"].od, m["1x2d"].od, m["1x2a"].od]), w]); books.add(b); }
      if (m.toto && m.totu && m.toto.ln === m.totu.ln) acc.ov.push([E.devigProp([m.toto.od, m.totu.od])[0], w, m.toto.ln]);
    }
  }
  const av = a => a.length ? E.sum(a.map(x => x[0] * x[1])) / E.sum(a.map(x => x[1])) : null;
  if (US) return { books: [...books], q: av(acc.ml), mm: av(acc.mu), mt: av(acc.tot) };
  const q = acc.x.length ? [0, 1, 2].map(i => av(acc.x.map(([p, w]) => [p[i], w]))) : null; let ov = null; if (acc.ov.length) { const ln = acc.ov.slice().sort((a, b) => acc.ov.filter(x => x[2] === b[2]).length - acc.ov.filter(x => x[2] === a[2]).length)[0][2]; ov = { ln, p: av(acc.ov.filter(x => x[2] === ln)) }; }
  return { books: [...books], q, ov };
}
function predict(g, skip) {
  const pure = Cfg.all.method === "pure", key = g.id + "|" + (skip || "") + "|" + pure; if (Pred.c[key] !== undefined) return Pred.c[key];
  const raw = rawModel(g), M = market(g, skip); let G = null;
  if (g.sport !== "soccer") {
    const P = DB[g.sport].params, kt = g.sport === "nba"; const useM = !pure && M.mm != null, useT = !pure && M.mt != null; if (raw || useM || M.q != null) {
      const mm = useM ? M.mm + (raw ? P.km * (raw.mm - M.mm) : 0) : raw?.mm ?? null, mt = useT ? M.mt + (raw ? P.kt * (raw.mt - M.mt) : 0) : raw?.mt ?? null;
      if (mm != null && mt != null) { G = { id: g.id, sport: g.sport, mm, mt, sm: useM ? P.s_res : P.sm, st: useT ? P.s_tot : P.st }; G.pm = E.marginPmf(mm, G.sm, useM ? P.kwm : P.kw, kt); G.pt = E.totalPmf(mt, G.st); const e = E.sideFromMargin(G.pm, "h", 0); G.rawP = raw ? E.ncdf(raw.mm / raw.sm) : null; G.pML = !pure && M.q != null ? E.sigmoid(P.blend[0] + P.blend[1] * E.logit(M.q) + P.blend[2] * E.logit(G.rawP ?? M.q)) : e.win + e.push / 2; G.p = [G.pML, 1 - G.pML]; G.ph = (mt + mm) / 2; G.pa = (mt - mm) / 2; }
    }
  } else {
    const S = DB.soccer.params; let l, m, rho = raw?.rho ?? -.06; if (!pure && M.q) { const k = S.blend[0], z = M.q.map(x => x ** k), s = E.sum(z), q = z.map(x => x / s), ov = M.ov ? E.sigmoid(S.blend_ou[0] + S.blend_ou[1] * E.logit(M.ov.p)) : null, r = E.impliedGoals(q, ov, M.ov?.ln, rho); l = r.l; m = r.m; } else if (raw) { l = raw.l; m = raw.m; }
    if (l) { G = { id: g.id, sport: "soccer", l, m, rho, ht: raw?.ht ?? .44, M: E.dcMatrix(l, m, rho) }; G.p = E.x12(G.M); G.rawP = raw ? E.x12(E.dcMatrix(raw.l, raw.m, raw.rho)) : null; }
  }
  if (G) { G.raw = raw; G.mkt = M; G.basis = M.books.length && !pure ? "market" : "model"; } return Pred.c[key] = G;
}
/* probabilidad de una pata (usa la línea de dinero calibrada cuando existe) */
function legP(G, leg) { if (!G) return null; if (leg.mk === "ml" && G.pML != null) { const t = E.sideFromMargin(G.pm, "h", 0).push, w = (leg.sel === "h" ? G.pML : 1 - G.pML) * (1 - t); return { win: w, push: t, loss: 1 - w - t }; } return E.legProb(G, leg); }

/* ---------- evaluación de un precio ---------- */
const MKN = { ml: "Ganador", sp: "Hándicap", tot: "Total", "1x2": "1X2", dc: "Doble oportunidad", dnb: "Empate no acción", btts: "Ambos anotan", tth: "Total local", tta: "Total visita", cs: "Marcador exacto", cs0h: "Portería a cero local", cs0a: "Portería a cero visita", ht05: "Gol en 1.ª mitad", corners: "Córners", tarjetas: "Tarjetas", tiros: "Tiros", tiros_puerta: "Tiros a puerta", prop: "Prop de jugador" };
const PN = { pts: "Puntos", reb: "Rebotes", ast: "Asistencias", tpm: "Triples", stl: "Robos", blk: "Bloqueos", pra: "Pts+Reb+Ast", pr: "Pts+Reb", pa: "Pts+Ast", ra: "Reb+Ast" };
function mkName(g, o) { if (o.mk === "sp") return g.sport === "nba" ? "Spread" : g.sport === "nfl" ? "Spread" : "Hándicap asiático"; if (o.mk === "ml") return "Moneyline"; if (o.mk === "tot") return g.sport === "soccer" ? "Total de goles" : "Total de puntos"; return MKN[o.mk] || o.mk; }
const sgn = x => (x > 0 ? "+" : "") + (+x.toFixed(2));
function selName(g, o) {
  const h = teamShort(g, "h"), a = teamShort(g, "a"), ou = o.sel === "o" ? "Más de " : "Menos de ";
  switch (o.mk) { case "ml": case "dnb": return o.sel === "h" ? h : a; case "1x2": return o.sel === "d" ? "Empate" : o.sel === "h" ? h : a; case "sp": return `${o.sel === "h" ? h : a} ${sgn(o.ln)}`; case "tot": return ou + o.ln; case "tth": return `${h}: ${ou.toLowerCase()}${o.ln}`; case "tta": return `${a}: ${ou.toLowerCase()}${o.ln}`; case "btts": return o.sel === "y" ? "Sí" : "No"; case "dc": return o.sel === "1x" ? `${h} o empate` : o.sel === "x2" ? `${a} o empate` : "Sin empate"; case "cs": return o.sel; case "cs0h": case "cs0a": return o.sel === "y" ? "Sí" : "No"; case "ht05": return o.sel === "o" ? "Sí" : "No"; case "prop": return `${o.player}: ${ou.toLowerCase()}${o.ln} ${PN[o.stat]}`; } return `${ou}${o.ln}`;
}
function secondary(g, k) { const r = rawModel(g)?.sec?.[k]; if (!r) return null; const P = DB.soccer.params.sec[k]; const d = m => E.countDist(m, m * Math.max(P.phi, 1.001)), t = m => E.countDist(m, m * Math.max(P.phi_t, 1.001)); return { h: r[0], a: r[1], tot: r[0] + r[1], dist: d(r[0] + r[1]), dh: t(r[0]), da: t(r[1]) }; }
/* consenso (sin margen) para la selección exacta de la oferta */
function noVig(g, o) { o = { ...o, b: bookName(o.b) }; const set = o.mk === "1x2" ? ["h", "d", "a"] : ["ml", "sp", "dnb"].includes(o.mk) ? ["h", "a"] : o.mk === "btts" ? ["y", "n"] : ["o", "u"]; const by = {}; for (const x of Odds.cur(g.id)) if (x.mk === o.mk && (x.player || "") === (o.player || "") && (x.stat || "") === (o.stat || "")) (by[x.b] = by[x.b] || {})[x.sel] = x; const f = B => { const r = set.map(s => B?.[s]); if (r.some(x => !x)) return null; if (o.ln != null && Math.abs((B[o.sel].ln) - o.ln) > .01) return null; return E.devigProp(r.map(x => x.od))[set.indexOf(o.sel)]; }; const own = f(by[o.b]), oth = Object.keys(by).filter(b => b !== o.b).map(b => f(by[b])).filter(x => x != null); return { own, others: oth, cons: oth.length ? E.sum(oth) / oth.length : null }; }
const spc1 = v => (v * 100).toFixed(1).replace(/^-0\.0$/, "0.0") + " %";
function evaluate(g, o) {
  const C = Cfg.all; let pr, G, basis, nref = 0, sample = 0, valid = null;
  if (o.mk === "prop") { const pj = project(o.pid, g ? (DB.nba_players.players[o.pid]?.t === g.h ? g.a : g.h) : null, { min: o.min }); if (!pj) return null; const s = E.settle(pj[o.stat].dist, 0, o.sel === "o" ? -o.ln : o.ln, o.sel === "o" ? 1 : -1); pr = s; basis = "model"; sample = pj.gp; valid = "exp"; }
  else if (["corners", "tarjetas", "tiros", "tiros_puerta"].includes(o.mk)) { const s = secondary(g, o.mk); if (!s) return null; const d = o.side === "h" ? s.dh : o.side === "a" ? s.da : s.dist; pr = E.settle(d, 0, o.sel === "o" ? -o.ln : o.ln, o.sel === "o" ? 1 : -1); basis = "model"; sample = rawModel(g).n; valid = "exp"; }
  else { const ext = market(g, o.b); G = ext.books.length ? predict(g, o.b) : predict(g); pr = legP(G, o); if (!pr) return null; nref = ext.books.length; basis = G.basis; sample = G.raw?.n || 0; valid = basis === "market" ? "cal" : "exp"; }
  const nv = noVig(g, o), implied = 1 / o.od, p = pr.win / (pr.win + pr.loss), evv = E.evPush(pr.win, pr.push, o.od), /* edge según la especificación: contra la probabilidad sin margen de la MISMA casa; si solo se conoce un lado, contra la implícita (más exigente) */ q = nv.own ?? implied, edge = p - q, ageH = o.at ? (Date.now() - Date.parse(o.at)) / 36e5 : 0, av = availability(g), c = { };
  c.valid = valid === "cal" ? 30 : 12; c.refs = nref >= 3 ? 25 : nref === 2 ? 18 : nref === 1 ? 12 : 0; c.fresh = ageH < 1 ? 20 : ageH < 6 ? 15 : ageH < 24 ? 8 : 0; c.sample = Math.round(15 * Math.min(1, sample / 15)); c.avail = g.sport === "soccer" ? 3 : !av.known ? 3 : av.critical.length ? 4 : 10;
  const fails = []; if (!(evv * 100 > C.evMin)) fails.push(`EV ${spc1(evv)} (mínimo ${C.evMin} %)`); if (!(edge * 100 > C.edgeMin)) fails.push(`Edge ${(edge * 100).toFixed(1)} pp (mínimo ${C.edgeMin} pp)`); if (ageH > C.maxAge) fails.push(`Momio de hace ${Math.round(ageH)} h`); if (sample < 10) fails.push("Muestra insuficiente"); if (C.needValid && !(valid === "cal" && nref > 0)) fails.push(nref ? "Mercado experimental" : "Sin otra casa como referencia"); if (C.blockCritical && av.critical.length) fails.push("Disponibilidad sin resolver: " + av.critical.map(x => x.p.replace(/ \(.*/, "")).slice(0, 2).join(", ")); const st = status(g).k; if (st !== "pre") fails.push("Partido iniciado o terminado");
  /* incertidumbre: rango de probabilidad según modelo puro vs combinado y error de muestreo */
  const rp = G?.raw && basis === "market" ? legP(predictPure(g), o) : null; const pp = rp ? rp.win / (rp.win + rp.loss) : p, half = Math.max(.02, basis === "market" ? .025 + (3 - Math.min(3, nref)) * .008 : .07); const lo = Math.max(.001, p - half), hi = Math.min(.999, p + half);
  return { g, o, pr, p, implied, q, own: nv.own, cons: nv.cons, fair: 1 / p, ev: evv, edge, min: E.minOdds(pr.win, pr.push, C.evMin / 100), basis, nref, sample, valid, conf: E.sum(Object.values(c)), comp: c, fails, ok: !fails.length, pure: pp, lo, hi, evLo: E.evPush(lo * (1 - pr.push), pr.push, o.od), evHi: E.evPush(hi * (1 - pr.push), pr.push, o.od), ageH, crit: av.critical, G };
}
const _pp = {}; function predictPure(g) { const k = g.id; if (_pp[k]) return _pp[k]; const raw = rawModel(g); if (!raw) return null; const G = g.sport === "soccer" ? { sport: "soccer", ...raw, M: E.dcMatrix(raw.l, raw.m, raw.rho) } : { sport: g.sport, ...raw, pm: E.marginPmf(raw.mm, raw.sm, DB[g.sport].params.kw, g.sport === "nba"), pt: E.totalPmf(raw.mt, raw.st) }; return _pp[k] = G; }
/** Recorre todos los precios de los partidos dados. */
function scan(games, { all = false } = {}) { const out = []; for (const g of games) { if (!all && status(g).k !== "pre") continue; for (const o of Odds.cur(g.id)) { if (o.ref) continue; const r = evaluate(g, o); if (r) out.push(r); } } return out.sort((a, b) => b.ev - a.ev); }

/* ---------- jugadores ---------- */
function project(pid, opp, { min } = {}) {
  const P = DB.nba_players, p = P.players[pid]; if (!p) return null; const m = min || p.min, D = opp && P.opp[opp], out = { gp: p.gp, min: m, p };
  for (const k of Object.keys(P.params)) { const q = P.params[k], mu = Math.max(.02, m * p.r[k] * (1 + q.opp * ((D?.[k] ?? 1) - 1)) * q.sc), v = Math.max(mu * 1.02, q.v1 * mu + q.v2 * mu * mu); const dist = E.countDist(mu, v); out[k] = { mu, v, dist, lo: E.quantile(dist, .1), md: E.quantile(dist, .5), hi: E.quantile(dist, .9), over: L => { let s = 0; for (let i = Math.floor(L) + 1; i < dist.length; i++) s += dist[i]; return s; } }; }
  return out;
}
function doubles(pj, n = 20000) { const R = DB.nba_players.corr, L = [[1, 0, 0], [R[0][1], 0, 0], [R[0][2], 0, 0]]; L[1][1] = Math.sqrt(1 - L[1][0] ** 2); L[2][1] = (R[1][2] - L[2][0] * L[1][0]) / L[1][1]; L[2][2] = Math.sqrt(Math.max(.01, 1 - L[2][0] ** 2 - L[2][1] ** 2)); const r = E.rng(11), g = () => Math.sqrt(-2 * Math.log(r() + 1e-12)) * Math.cos(6.283185 * r()); const t = ["pts", "reb", "ast"].map(k => { const c = 1 - pj[k].over(9.5); return c; }); let d = 0, td = 0; for (let i = 0; i < n; i++) { const z = [g(), g(), g()]; let c = 0; for (let j = 0; j < 3; j++) { const x = L[j][0] * z[0] + L[j][1] * z[1] + L[j][2] * z[2]; if (E.ncdf(x) > t[j]) c++; } if (c > 1) d++; if (c > 2) td++; } return { dd: d / n, td: td / n }; }
function withWithout(pid, mate) { const L = DB.log.r, me = L.filter(r => r[0] === +pid), mt = new Set(L.filter(r => r[0] === +mate).map(r => r[1] + r[2])); const agg = a => a.length ? { n: a.length, min: E.sum(a.map(r => r[4])) / a.length, pts: E.sum(a.map(r => r[5])) / a.length, reb: E.sum(a.map(r => r[6])) / a.length, ast: E.sum(a.map(r => r[7])) / a.length, fga: E.sum(a.map(r => r[11])) / a.length } : null; return { with: agg(me.filter(r => mt.has(r[1] + r[2]))), without: agg(me.filter(r => !mt.has(r[1] + r[2]))) }; }

/* ---------- proveedores en vivo ---------- */
const ESPN = {
  paths: { nba: "basketball/nba", nfl: "football/nfl", E0: "soccer/eng.1", SP1: "soccer/esp.1", I1: "soccer/ita.1", D1: "soccer/ger.1", F1: "soccer/fra.1", MX: "soccer/mex.1", UCL: "soccer/uefa.champions", UEL: "soccer/uefa.europa", UECL: "soccer/uefa.europa.conf", MLS: "soccer/usa.1", LIB: "soccer/conmebol.libertadores", SUD: "soccer/conmebol.sudamericana" },
  names: { UCL: "Champions League", UEL: "Europa League", UECL: "Conference League", MLS: "MLS", LIB: "Copa Libertadores", SUD: "Copa Sudamericana" }, ok: null,
  async get(url) { const c = new AbortController(), t = setTimeout(() => c.abort(), 9000); try { const base = Cfg.all.backend; const r = await fetch(base ? base.replace(/\/$/, "") + "/api/espn?u=" + encodeURIComponent(url) : "https://site.api.espn.com/apis/site/v2/sports/" + url, { signal: c.signal }); if (!r.ok) throw new Error("HTTP " + r.status); return await r.json(); } finally { clearTimeout(t); } },
  async board(lg, day) { const j = await this.get(`${this.paths[lg]}/scoreboard${day ? "?dates=" + day.replace(/-/g, "") : ""}`); this.merge(lg, j); return j; },
  merge(lg, j) {
    const now = new Date().toISOString(), rows = [];
    for (const e of j.events || []) {
      const c = e.competitions?.[0]; if (!c) continue; const H = c.competitors.find(x => x.homeAway === "home"), A = c.competitors.find(x => x.homeAway === "away"); if (!H || !A) continue; const s = (e.status || c.status)?.type || {}, sport = lg === "nba" || lg === "nfl" ? lg : "soccer"; const fix = x => ({ LAR: "LA", WSH: lg === "nfl" ? "WAS" : "WSH" }[x] || x);
      let g = Games.list.find(x => x.espn === e.id); if (!g && sport === "soccer") { const k = dkey(e.date); g = Games.list.find(x => x.lg === lg && Math.abs(Date.parse(x.utc) - Date.parse(e.date)) < 1728e5 && sameTeam(x.h, H.team) && sameTeam(x.a, A.team)); }
      if (!g) { g = { id: "espn-" + e.id, sport, lg, utc: e.date, h: sport === "soccer" ? H.team.displayName : fix(H.team.abbreviation), a: sport === "soccer" ? A.team.displayName : fix(A.team.abbreviation), hs: null, as: null, espn: e.id, src: "espn-live", day: dkey(e.date) }; if (this.names[lg]) LGN[lg] = this.names[lg]; Games.list.push(g); Games.map[g.id] = g; }
      g.espn = e.id; g.utc = e.date; g.day = dkey(e.date); g.noTime = false; g.venue = c.venue?.fullName || g.venue; if (e.weather?.temperature != null) g.wx = { f: e.weather.temperature, d: e.weather.displayValue, at: now }; const st = s.state, nm = s.name || "";
      if (st === "in") g.live = { k: "live", t: (e.status || c.status).type.shortDetail || s.detail, h: +H.score, a: +A.score, period: (e.status || c.status).period, clock: (e.status || c.status).displayClock, at: now, sit: c.situation, stats: [H.statistics, A.statistics] }; else delete g.live; if (/POSTPONED|CANCEL|SUSPEND|DELAY/.test(nm)) g.st0 = nm; if (s.completed) { g.hs = +H.score; g.as = +A.score; }
      const o = c.odds?.[0], b = bookName(o?.provider?.name || "DraftKings"); const f = v => { const n = parseFloat(String(v ?? "").replace(/[ou]/i, "")); return isNaN(n) ? null : n; }; if (o && st === "pre") { const P = (sel, mk, am, ln, op) => { const v = typeof am === "object" ? am?.close?.odds ?? am?.current?.odds : am, d = E.parseOdds(String(v ?? "").replace("EVEN", "+100")); if (d) rows.push({ g: g.id, b, mk, sel, ln: ln ?? null, od: d, am: E.d2a(d), at: now, src: "espn-live", ...(op?.odds && E.parseOdds(op.odds) ? { open: { od: E.parseOdds(op.odds), ln: f(op.line) } } : {}) }); }; const mk = sport === "soccer" ? "1x2" : "ml"; P("h", mk, o.moneyline?.home?.close?.odds ?? o.homeTeamOdds?.moneyLine, null, o.moneyline?.home?.open); P("a", mk, o.moneyline?.away?.close?.odds ?? o.awayTeamOdds?.moneyLine, null, o.moneyline?.away?.open); if (mk === "1x2") P("d", mk, o.moneyline?.draw?.close?.odds ?? o.drawOdds?.moneyLine, null, o.moneyline?.draw?.open); const sl = f(o.pointSpread?.home?.close?.line), sa = f(o.pointSpread?.away?.close?.line); if (sl != null && sport !== "soccer") { P("h", "sp", o.pointSpread.home.close.odds, sl, o.pointSpread.home.open); P("a", "sp", o.pointSpread.away.close.odds, sa ?? -sl, o.pointSpread.away.open); } const tl = f(o.total?.over?.close?.line) ?? o.overUnder; if (tl) { P("o", "tot", o.total?.over?.close?.odds ?? o.overOdds, tl, o.total?.over?.open); P("u", "tot", o.total?.under?.close?.odds ?? o.underOdds, tl, o.total?.under?.open); } }
    }
    if (rows.length) { const seen = Odds.extra; for (const r of rows) { const p = seen.filter(x => x.g === r.g && x.b === r.b && x.mk === r.mk && x.sel === r.sel).pop(); if (!p || p.od !== r.od || p.ln !== r.ln) seen.push(r); else p.at = r.at; } Odds.bump(); } Games.list.sort((a, b) => a.utc < b.utc ? -1 : 1); _prev = null;
  },
  async injuries(sport) { const j = await this.get(this.paths[sport] + "/injuries"), rows = [], teams = []; const ST = { "Day-To-Day": "DTD", Out: "Out", Questionable: "Q", Doubtful: "D", "Injured Reserve": "IR" }; for (const t of j.injuries || []) { const ab = Object.entries(DB[sport].teams).find(([, x]) => norm(x.n) === norm(t.displayName))?.[0]; if (!ab) continue; teams.push(ab); for (const i of (t.injuries || []).filter(i => !["Active", "Probable"].includes(i.status))) rows.push({ t: ab, p: i.athlete?.displayName + (sport === "nfl" ? ` (${i.athlete?.position?.abbreviation || ""})` : ""), st: ST[i.status] || i.status, why: i.details?.type || "", ret: i.details?.returnDate || "" }); } (DB.liveInj = DB.liveInj || {})[sport] = { at: new Date().toISOString(), src: "espn-live", teams, rows }; Pred.clear(); },
  async sync(day = today()) { let ok = 0; const L = ["nba", "nfl", "E0", "SP1", "I1", "D1", "F1", "MX", "UCL", "MLS"]; await Promise.all(L.map(l => this.board(l, l === "nfl" ? null : day).then(() => ok++, () => {}))); this.ok = ok > 0; Sources.set("espn-live", ok ? "ok" : "off", ok ? `${ok} de ${L.length} ligas leídas` : "El navegador no pudo conectar. En la vista previa de Claude las conexiones externas están bloqueadas; funciona al instalar la app."); if (ok) { await Promise.all(["nba", "nfl"].map(s => this.injuries(s).then(() => Sources.set("espn-inj-" + s, "ok", "Actualizada"), () => {}))); Bus.emit("odds"); } return ok; }
};
function sameTeam(n, t) { const a = norm(n).replace(/\b(fc|cf|afc)\b/g, "").trim(), c = [t.displayName, t.shortDisplayName, t.name, t.location].filter(Boolean).map(x => norm(x).replace(/\b(fc|cf|afc)\b/g, "").trim()); const X = { "man united": "manchester united", "man city": "manchester city", "nottm forest": "nottingham forest", "ath madrid": "atletico madrid", "ath bilbao": "athletic club", "paris sg": "paris saintgermain", "sociedad": "real sociedad", "espanol": "espanyol", "vallecano": "rayo vallecano", "ein frankfurt": "eintracht frankfurt", "mgladbach": "borussia monchengladbach", "milan": "ac milan", "inter": "internazionale", "fc koln": "fc cologne", "hamburg": "hamburg sv", "atletico de san luis": "atl san luis", "santander": "racing santander", "la coruna": "deportivo la coruna", "celta": "celta vigo" }[a] || a; return c.some(x => x === X || x === a || x.startsWith(a + " ") || (a.length > 4 && x.includes(a))); }
/* servidor propio: momios de varias casas y alineaciones ya normalizados */
const Server = {
  async detect() { if (Cfg.all.backend) return; try { const r = await fetch("api/health"); if (r.ok && (r.headers.get("content-type") || "").includes("json")) { UI.srv = (await r.json()).keys; Cfg.set({ backend: location.origin }); } } catch { } },
  async sync() { const b = Cfg.all.backend; if (!b) return 0; const r = await fetch(b.replace(/\/$/, "") + "/api/odds"); if (!r.ok) return 0; const j = await r.json(), rows = []; for (const o of j.rows || []) { const g = Games.list.find(g => g.sport === o.sport && Math.abs(Date.parse(g.utc) - Date.parse(o.commence)) < 432e5 && sameTeam(g.sport === "soccer" ? g.h : teamName(g, "h"), { displayName: o.home }) && sameTeam(g.sport === "soccer" ? g.a : teamName(g, "a"), { displayName: o.away })); if (g) rows.push({ g: g.id, b: o.book, mk: o.mk, sel: o.sel, ln: o.ln, od: o.od, am: E.d2a(o.od), at: o.at, src: "servidor" }); } const has = new Set(Odds.extra.map(o => [o.g, o.b, o.mk, o.sel, o.ln, o.od].join())); const nw = rows.filter(o => !has.has([o.g, o.b, o.mk, o.sel, o.ln, o.od].join())); Odds.extra.push(...nw); if (nw.length) Odds.bump(); Sources.set("servidor", "ok", rows.length + " momios"); return rows.length; }
};
/* clima: Open-Meteo, estadios abiertos NFL */
const GEO = { ARI: [33.53, -112.26, 1], ATL: [33.76, -84.4, 1], BAL: [39.28, -76.62], BUF: [42.77, -78.79], CAR: [35.23, -80.85], CHI: [41.86, -87.62], CIN: [39.1, -84.52], CLE: [41.51, -81.7], DAL: [32.75, -97.09, 1], DEN: [39.74, -105.02], DET: [42.34, -83.05, 1], GB: [44.5, -88.06], HOU: [29.68, -95.41, 1], IND: [39.76, -86.16, 1], JAX: [30.32, -81.64], KC: [39.05, -94.48], LA: [33.95, -118.34, 1], LAC: [33.95, -118.34, 1], LV: [36.09, -115.18, 1], MIA: [25.96, -80.24], MIN: [44.97, -93.26, 1], NE: [42.09, -71.26], NO: [29.95, -90.08, 1], NYG: [40.81, -74.07], NYJ: [40.81, -74.07], PHI: [39.9, -75.17], PIT: [40.45, -80.02], SEA: [47.6, -122.33], SF: [37.4, -121.97], TB: [27.98, -82.5], TEN: [36.17, -86.77], WAS: [38.91, -76.86] };
async function weather(g) { const z = GEO[g.h]; if (!z || g.sport !== "nfl") return null; const u = `https://api.open-meteo.com/v1/forecast?latitude=${z[0]}&longitude=${z[1]}&hourly=temperature_2m,precipitation_probability,precipitation,snowfall,wind_speed_10m,wind_direction_10m&timezone=UTC&start_date=${g.utc.slice(0, 10)}&end_date=${g.utc.slice(0, 10)}`; try { const c = new AbortController(), t0 = setTimeout(() => c.abort(), 6000), r = await fetch(u, { signal: c.signal }), j = await r.json(), i = +g.utc.slice(11, 13), h = j.hourly; clearTimeout(t0); Sources.set("open-meteo", "ok", "Pronóstico leído"); return { t: h.temperature_2m[i], pp: h.precipitation_probability[i], mm: h.precipitation[i], sn: h.snowfall[i], w: h.wind_speed_10m[i], wd: h.wind_direction_10m[i], at: new Date().toISOString() }; } catch { Sources.set("open-meteo", "off", "Sin respuesta"); const w = g.wx || DB.snapshot.wx?.[g.id]; return w ? { espn: 1, t: Math.round((w.f - 32) / 1.8), d: WX[String(w.d || "").toLowerCase()] || w.d || "", at: w.at } : null; } }
const WX = { sunny: "soleado", clear: "despejado", "mostly clear": "mayormente despejado", "mostly sunny": "mayormente soleado", "partly sunny": "parcialmente soleado", "partly cloudy": "parcialmente nublado", "intermittent clouds": "nubes intermitentes", "mostly cloudy": "mayormente nublado", cloudy: "nublado", overcast: "cubierto", "dreary (overcast)": "cubierto", dreary: "cubierto", fog: "niebla", "hazy sunshine": "sol con bruma", "hazy moonlight": "bruma", showers: "chubascos", rain: "lluvia", snow: "nieve", flurries: "nevisca", "t-storms": "tormentas", "thunderstorms": "tormentas", "freezing rain": "lluvia helada", sleet: "aguanieve", "rain and snow": "lluvia y nieve", windy: "ventoso", cold: "frío", "mostly cloudy w/ showers": "nublado con chubascos", "mostly cloudy w/ snow": "nublado con nieve" };

/* ---------- IA ---------- */
const AI = {
  s: undefined, lim: null,
  async ready() { if (this.s !== undefined) return this.s; if (window.claude?.use) { try { this.s = await Promise.race([claude.use("sample"), new Promise(r => setTimeout(() => r(null), 15000))]); if (this.s) this.lim = await this.s.limits().catch(() => ({})); } catch { this.s = null; } } if (!this.s && Cfg.all.backend) { this.s = null; this.back = true; } return this.s = this.s || null; },
  async available() { return !!(await this.ready()) || !!Cfg.all.backend; },
  async ask(input, o = {}) { const s = await this.ready(); if (s) { const op = { ...o }; if (op.webSearch && !this.lim?.webSearch) delete op.webSearch; if (op.webSearch) delete op.tools; return s(input, op); } if (Cfg.all.backend) return this.viaBackend(input, o); throw { code: "not_granted", message: "Sin IA" }; },
  async json(input, o = {}) { const s = await this.ready(); if (s && !o.webSearch) return s.json(input, o); const r = await this.ask(input, { ...o, cache: false }); const m = r.text.match(/```(?:json)?\s*([\s\S]*?)```/) || r.text.match(/([\[{][\s\S]*[\]}])/); const v = JSON.parse(m[1]); if (v && typeof v === "object" && !Array.isArray(v)) v._sources = r.sources || []; return v; },
  async viaBackend(input, o) { const imgs = await Promise.all((o.images || []).map(async b => ({ type: b.type, data: await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result.split(",")[1]); f.readAsDataURL(b); }) }))); const r = await fetch(Cfg.all.backend.replace(/\/$/, "") + "/api/ai", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ messages: typeof input === "string" ? [{ role: "user", content: input }] : input, images: imgs, web: !!o.webSearch }), signal: o.signal }); if (!r.ok) throw { code: "error", message: (await r.json().catch(() => ({}))).detail || "El servidor no respondió" }; const j = await r.json(); o.onText?.({ text: j.text, delta: j.text }); return j; },
  err(e) { return { not_granted: "La IA no está disponible en esta vista. Abre la app en Claude o conecta tu servidor en Configuración.", rate_limited: "Llegaste al límite de uso por ahora. Intenta en unos minutos." }[e?.code] || (e?.name === "AbortError" ? "Análisis detenido." : "La IA no respondió: " + (e?.message || "error desconocido")); }
};
/** Busca en la web momios/lesiones de un partido y los devuelve con fuentes. Nada se guarda sin URL. */
async function webRefresh(g) {
  const L = teamName(g, "h"), V = teamName(g, "a"), three = g.sport === "soccer";
  const v = await AI.json(`Busca en la web información ACTUAL del partido ${V} (visitante) en ${L} (local), ${LGN[g.lg] || g.lg}, ${g.utc} UTC. Necesito momios vigentes por casa de apuestas y bajas confirmadas o dudosas.\nReglas: solo datos que aparezcan literalmente en las páginas encontradas; si no hay, deja arreglos vacíos; nunca estimes. Momios en formato americano. La línea del hándicap va desde la perspectiva de cada equipo.\nResponde SOLO un JSON: {"odds":[{"book":"","market":"${three ? "1x2|total" : "moneyline|spread|total"}","sel":"home|away${three ? "|draw" : ""}|over|under","line":null,"american":-110,"url":"https://"}],"injuries":[{"team":"home|away","player":"","status":"Out|Questionable|Doubtful|Probable","detail":"","url":"https://"}],"score":null,"note":""}`, { webSearch: true });
  const at = new Date().toISOString(), MK = { moneyline: "ml", spread: "sp", total: "tot", "1x2": "1x2" }, SL = { home: "h", away: "a", draw: "d", over: "o", under: "u" };
  const rows = (v.odds || []).map(o => { const d = E.parseOdds((o.american > 0 ? "+" : "") + o.american), mk = MK[o.market] === "ml" && three ? "1x2" : MK[o.market]; return d && mk && SL[o.sel] && /^https?:/.test(o.url || "") && o.book ? { g: g.id, b: String(o.book).slice(0, 30), mk, sel: SL[o.sel], ln: mk === "sp" || mk === "tot" ? +o.line : null, od: d, am: E.d2a(d), at, src: "ia-web", url: o.url } : null; }).filter(o => o && !((o.mk === "sp" || o.mk === "tot") && isNaN(o.ln)));
  if (rows.length) Odds.add(rows); Sources.set("ia-web", "ok", `${rows.length} momios leídos con búsqueda web`); return { rows, inj: (v.injuries || []).filter(i => i.player), note: v.note, sources: v._sources || [] };
}
