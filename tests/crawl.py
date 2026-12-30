"""Recorre todas las secciones y toca cada botón. Uso: python tests/crawl.py http://localhost:8123 [carpeta de capturas]"""
import sys, json
from playwright.sync_api import sync_playwright
URL = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else None
V = ["inicio","calendario","picks","nba","nfl","soccer","vivo","analizador","parlays","momios","prediccion","estadisticas","jugadores","lesiones","apuestas","bankroll","historial","favoritos","alertas","ajustes"]
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox","--disable-dev-shm-usage"])
    for name, vp in (("m", {"width": 390, "height": 844}), ("d", {"width": 1360, "height": 900})):
        c = b.new_context(viewport=vp, device_scale_factor=2 if name == "m" else 1, has_touch=name == "m", timezone_id="America/Mexico_City", locale="es-MX"); pg = c.new_page()
        pg.on("pageerror", lambda e: errs.append((name, pg.url.split("#")[-1], str(e)[:200])))
        pg.on("console", lambda m: errs.append((name, pg.url.split("#")[-1], m.text[:200])) if m.type == "error" and not any(x in m.text for x in ("ERR_", "Failed to load", "CORS")) else None)
        pg.goto(URL); pg.wait_for_selector(".hero", timeout=20000); pg.wait_for_timeout(500)
        gid = pg.evaluate("['nba-401910225','nfl-401873156','E0|2026-12-30|Newcastle|Nott\\'m Forest','MX|2027-01-09|América|Necaxa'].map(gkey)")
        for v in V + gid:
            pg.evaluate("h=>{location.hash=h}", v); pg.wait_for_timeout(350)
            if pg.locator("text=No se pudo mostrar").count(): errs.append((name, v, "vista rota: " + pg.locator(".nobet p").first.inner_text()))
            ov = pg.evaluate("[...document.querySelectorAll('main *')].reduce((m,e)=>{if(e.closest('.scroll,.seg,.sug,svg,select')&&!e.matches('.scroll,.seg,.sug'))return m;const r=e.getBoundingClientRect();return r.width?Math.max(m,Math.round(r.right-innerWidth)):m},0)")
            if ov > 1: errs.append((name, v, f"desborda {ov}px"))
            und = pg.evaluate("/undefined|NaN|\\[object|Infinity/.exec(document.getElementById('main').innerText)?.[0]")
            if und: errs.append((name, v, "texto " + und))
            if OUT: pg.screenshot(path=f"{OUT}/{name}-{v}.png", full_page=name == "m" and v in ("inicio",))
            # segmentos y pestañas
            n = pg.locator("main .seg button").count()
            for i in range(n):
                btn = pg.locator("main .seg button").nth(i)
                if not btn.count(): continue
                btn.dispatch_event("click"); pg.wait_for_timeout(60)
                u = pg.evaluate("(/undefined|NaN|\\[object|Infinity/.exec(document.getElementById('main').innerText)||[])[0]||(document.body.innerText.includes('No se pudo mostrar')?'rota: '+document.querySelector('.nobet p').innerText:null)")
                if u: errs.append((name, v, f"pestaña {i}: {u}"))
                ov = pg.evaluate("[...document.querySelectorAll('main *')].reduce((m,e)=>{if(e.closest('.scroll,.seg,.sug,svg,select')&&!e.matches('.scroll,.seg,.sug'))return m;const r=e.getBoundingClientRect();return r.width?Math.max(m,Math.round(r.right-innerWidth)):m},0)")
                if ov > 1: errs.append((name, v, f"pestaña {i} desborda {ov}px"))
            pg.evaluate("Cfg.set({ledger:'real',odds:'am'});UI.pt.tab='resumen';UI.hist.sport='nfl'")
        acts = pg.evaluate("(()=>{const used=new Set();for(const f of Object.values(V))for(const m of f.toString().matchAll(/data-act=\"(\\w+)\"/g))used.add(m[1]);return [...used].filter(a=>!ACT[a])})()")
        if acts: errs.append((name, "-", f"acciones sin función: {acts}"))
        c.close()
    b.close()
print(json.dumps(errs, ensure_ascii=False, indent=1) if errs else "sin errores")
