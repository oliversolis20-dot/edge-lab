/* Carga data.js en Node con los JSON reales para probar sin navegador. */
const fs = require("fs"), vm = require("vm"), path = require("path"); const W = path.join(__dirname, "../web");
module.exports = async function (now) {
  const ls = {}; const ctx = { console, setTimeout, clearTimeout, Intl, structuredClone, AbortController, Math, JSON, localStorage: { getItem: k => ls[k] ?? null, setItem: (k, v) => ls[k] = v }, fetch: async u => ({ ok: true, json: async () => JSON.parse(fs.readFileSync(path.join(W, u), "utf8")) }) }; ctx.window = ctx; ctx.self = ctx;
  if (now) { const RD = Date; ctx.Date = class extends RD { constructor(...a) { a.length ? super(...a) : super(now); } static now() { return RD.parse(now); } }; }
  vm.createContext(ctx); for (const f of ["engine.js", "data.js"]) vm.runInContext(fs.readFileSync(path.join(W, "js", f), "utf8"), ctx, { filename: f });
  await vm.runInContext("loadAll(()=>{})", ctx); return s => vm.runInContext(s, ctx);
};
