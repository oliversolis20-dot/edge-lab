"""Foto de la jornada: momios, lesiones, tabla y calendario leídos de páginas públicas el 29-30 dic 2026.
Cada bloque lleva fuente y hora de lectura. No se rellena nada que la fuente no mostrara."""
import json, sys
from pathlib import Path
out = Path(sys.argv[1]); nfl = json.loads((out/"nfl.json").read_text()); 
a2d = lambda a: round(1+a/100, 4) if a > 0 else round(1+100/abs(a), 4)
O = []
def add(g, b, mk, sel, am, at, src, ln=None): O.append({"g": g, "b": b, "mk": mk, "sel": sel, "ln": ln, "am": am, "od": a2d(am), "at": at, "src": src, **({"ref": 1} if b.startswith("Referencia") else {})})
def us(g, b, at, src, sp_h, ph, pa, tot, po, pu, mh, ma):
    add(g,b,"sp","h",ph,at,src,sp_h); add(g,b,"sp","a",pa,at,src,-sp_h); add(g,b,"tot","o",po,at,src,tot); add(g,b,"tot","u",pu,at,src,tot); add(g,b,"ml","h",mh,at,src); add(g,b,"ml","a",ma,at,src)
# NBA · DraftKings vía ESPN · leído 2026-12-30 07:09 UTC
T = "2026-12-30T07:09Z"
for gid, row in {401910220:(-9.5,-105,-115,219.5,-112,-108,-371,295),401910221:(-8.5,-108,-112,220.5,-110,-109,-293,238),401910222:(11.5,-105,-115,226.5,-106,-114,433,-581),401910223:(-4.5,-104,-116,218.5,-110,-110,-167,141),401910224:(5.5,-108,-112,226.5,-110,-110,181,-217),401910225:(6.5,-104,-116,220.5,-106,-115,234,-288)}.items(): us(f"nba-{gid}","DraftKings",T,"espn-odds",*row)
# NFL semana 17 · DraftKings vía ESPN · leído 2026-12-29 23:01 UTC   (local: spread, precio local, precio visita, total, over, under, ML local, ML visita)
T = "2026-12-29T23:01Z"; ix = {(g["a"], g["h"]): g for g in nfl["games"] if g["wk"] == 17}
for (a,h), row in {("BAL","CIN"):(-10.5,-110,-109,51.5,-115,-104,-534,405),("WAS","JAX"):(-6.5,-110,-109,43.5,-111,-108,-292,238),("KC","LAC"):(7.5,-117,-103,43.5,-107,-113,310,-390),("LA","TB"):(3.5,-103,-117,40.5,-105,-115,163,-195),("BUF","MIA"):(17.5,-119,-101,43.5,-111,-108,900,-1600),("IND","CLE"):(-4.5,-111,-108,40.5,-115,-104,-237,196),("MIN","NYJ"):(4.5,-108,-111,37.5,-112,-107,172,-206),("NO","ATL"):(3,-112,-107,44.5,-114,-105,133,-157),("NYG","DAL"):(-3.5,-107,-112,53.5,-112,-107,-184,155),("PIT","TEN"):(2.5,-113,-106,37.5,-114,-105,112,-133),("SEA","CAR"):(3.5,-114,-105,45.5,-109,-110,152,-181),("LV","ARI"):(5.5,-107,-112,46.5,-110,-110,231,-282),("DET","CHI"):(-5.5,-107,-113,49.5,-112,-107,-225,187),("PHI","SF"):(-16.5,-118,-101,40.5,-115,-105,-1680,930),("DEN","NE"):(3,-117,-103,38.5,-110,-110,124,-146),("HOU","GB"):(-3.5,-107,-112,41.5,-114,-106,-166,140)}.items(): us(ix[(a,h)]["id"],"DraftKings",T,"espn-odds",*row)
# Segunda lectura del jueves, directa de la API de marcadores de ESPN, con línea de apertura
T = "2026-12-30T09:06Z"; gid = ix[("BAL","CIN")]["id"]; k0 = len(O); us(gid,"DraftKings",T,"espn-odds",-10.5,-110,-109,51.5,-115,-104,-516,394)
for o, (am, ln) in zip(O[k0:], ((-115,-1.5),(-105,1.5),(-110,51.5),(-110,51.5),(-130,None),(110,None))): o["open"] = {"od": a2d(am), "ln": ln}
# NFL · línea de referencia publicada por nflverse
for g in ix.values():
    if g["spread"] is not None and g["sph"] is not None: us(g["id"],"Referencia nflverse","2026-12-30T08:17Z","nflverse",-g["spread"],int(g["sph"]),int(g["spa"]),g["total"],int(g["ov"]),int(g["un"]),int(g["mlh"]),int(g["mla"]))
# Premier League 30 dic · DraftKings vía ESPN · leído 2026-12-30 01:07 UTC
T = "2026-12-30T01:07Z"
for (h,a), (mh,md,ma,ln,ov,un,eid) in {("Coventry","Brentford"):(340,310,-135,2.5,-170,135,401878730),("Crystal Palace","Bournemouth"):(265,280,-105,2.5,-145,120,401879193),("Fulham","Arsenal"):(550,340,-195,2.5,-125,100,401879191),("Man United","Sunderland"):(-170,330,425,2.5,-150,120,401879188),("Newcastle","Nott'm Forest"):(110,255,240,2.5,-125,100,401879187),("Aston Villa","Liverpool"):(150,290,155,3.5,105,-135,401879194),("Ipswich","Chelsea"):(390,330,-155,2.5,-160,130,401879189)}.items():
    g = f"E0|2026-12-30|{h}|{a}"
    for s,v in (("h",mh),("d",md),("a",ma)): add(g,"DraftKings","1x2",s,v,T,"espn-sb")
    add(g,"DraftKings","tot","o",ov,T,"espn-sb",ln); add(g,"DraftKings","tot","u",un,T,"espn-sb",ln)
MXT = [("Guadalajara",9,6,2,27,15),("Cruz Azul",10,2,5,37,27),("América",8,6,3,38,24),("Atlas",8,4,5,30,33),("Toluca",7,6,4,35,23),("Monterrey",8,3,6,29,25),("León",7,5,5,25,22),("Pachuca",7,4,6,31,20),("Tijuana",6,7,4,26,22),("Santos",8,1,8,24,22),("Pumas UNAM",5,6,6,24,28),("Querétaro",6,3,8,20,26),("Puebla",5,5,7,20,24),("Atlético de San Luis",5,5,7,20,25),("Tigres UANL",4,6,7,18,25),("Necaxa",3,5,9,19,30),("Atlante",3,5,9,16,27),("FC Juárez",3,3,11,16,37)]
assert sum(t[4] for t in MXT) == sum(t[5] for t in MXT) and all(sum(t[1:4]) == 17 for t in MXT)
MXF = [("2027-01-08T19:00","Atlante","Querétaro","Estadio Banorte"),("2027-01-08T21:00","Atlas","León","Estadio Jalisco"),("2027-01-08T21:00","FC Juárez","Cruz Azul","Estadio Olímpico Benito Juárez"),("2027-01-09T17:00","Atlético de San Luis","Pumas UNAM","Estadio Libertad Financiera"),("2027-01-09T19:00","América","Necaxa","Estadio Banorte"),("2027-01-09T19:00","Tigres UANL","Santos","Estadio Universitario"),("2027-01-09T21:00","Tijuana","Guadalajara","Estadio Caliente"),("2027-01-10T18:00","Toluca","Puebla","Estadio Nemesio Díez"),("2027-01-10T20:00","Pachuca","Monterrey","Estadio Hidalgo")]
for h,a,mh,ma in (("Atlante","Querétaro",114,200),("Atlas","León",114,200),("FC Juárez","Cruz Azul",420,-200)):
    d = "2027-01-08"; add(f"MX|{d}|{h}|{a}","Caliente (vía ESPN MX)","1x2","h",mh,"2026-12-30T08:20Z","espn-mx"); add(f"MX|{d}|{h}|{a}","Caliente (vía ESPN MX)","1x2","a",ma,"2026-12-30T08:20Z","espn-mx")
NBAI = """DET|Tolu Smith|DTD|rodilla|30 dic
DET|Jalen Duren|Out|isquiotibial; cuestionable vs Pelicans|30 dic
DET|John Collins|Out|tobillo|5 ene
DET|Taurean Prince|Out|rodilla|5 ene
DET|Cade Cunningham|Out|rodilla; trabajo en cancha|10 ene
NO|Saddiq Bey|DTD|enfermedad; cuestionable|30 dic
TOR|Nate Bittle|DTD|espinilla|30 dic
TOR|Immanuel Quickley|DTD|dedo; cuestionable|30 dic
TOR|Scottie Barnes|Out|esguince de rodilla derecha|5 ene
TOR|Trayce Jackson-Davis|Out|tobillo|5 ene
TOR|Kawhi Leonard|Out|artroscopia de rodilla|26 feb
WSH|Kristaps Porzingis|Out|enfermedad|15 ene
WSH|Moses Moody|Out|sin lesión listada; traspaso|15 ene
WSH|Draymond Green|DTD|sin lesión listada; traspaso|30 dic
WSH|Kyshawn George|DTD|ingle|30 dic
WSH|Will Riley|DTD|migraña|30 dic
WSH|Tristan Vukcevic|Out|cadera|5 ene
WSH|Justin Champagnie|Out|pie|25 feb
WSH|Jamir Watkins|Out|ligamento cruzado|2 abr
CHI|Zach Collins|DTD|enfermedad|29 dic
CHI|Nic Claxton|DTD|pie; probable|29 dic
CHI|Jalen Smith|Out|pantorrilla|4 ene
BOS|Devin Carter|DTD|muñeca derecha; cuestionable|30 dic
PHX|Dillon Brooks|Out|esguince de rodilla izquierda|2 ene
PHX|Koa Peat|Out|edema óseo de tobillo|2 ene
PHX|Mark Williams|Out|cirugía de hombro|3 feb
PHI|Jaylen Brown|Out|isquiotibial izquierdo|30 dic
PHI|Joel Embiid|DTD|tobillo; cuestionable|29 dic
PHI|LeBron James|DTD|espalda; cuestionable|29 dic
PHI|Ariel Hukporti|Out|tendón de Aquiles; temporada|1 oct
UTAH|Jusuf Nurkic|DTD|pie|30 dic
UTAH|Josh Okogie|DTD|espalda|30 dic
UTAH|Josh Green|Out|tobillo; autorizado a entrenar|1 ene
UTAH|Darryn Peterson|Out|aductor|4 ene
NY|Tyler Nickel|DTD|sin detalle|29 dic
NY|Mohamed Diawara|Out|pantorrilla|2 ene
NY|Miles McBride|Out|ingle|30 dic
GS|Anthony Davis|DTD|sin lesión listada; traspaso|30 dic
GS|Al Horford|DTD|descanso|30 dic
GS|Stephen Curry|DTD|contusión ósea en rodilla derecha|30 dic
GS|Will Richard|DTD|espalda baja|30 dic
GS|De'Anthony Melton|Out|rodilla|30 dic
GS|Jimmy Butler III|Out|rodilla|15 ene
HOU|Tari Eason|DTD|muslo; cuestionable|29 dic"""
NFLI = """BAL|Lamar Jackson (QB)|IR|pulgar; fuera los últimos dos juegos|
BAL|Tyler Huntley (QB)|IR|dedo del pie|
BAL|Rashod Bateman (WR)|Out|fuera por motivo no deportivo|
BAL|Devontez Walker (WR)|IR|rodilla|
BAL|Trey Hendrickson (LB)|IR|codo|
BAL|Marlon Humphrey (CB)|Q|cuello|31 dic
BAL|Kyle Hamilton (S)|Q|ingle|31 dic
CIN|Samaje Perine (RB)|Q|rodilla|31 dic
CIN|Cedric Johnson (DE)|Q|hombro|31 dic
CIN|Shemar Stewart (DE)|D|rodilla|31 dic
CIN|Cashius Howell (DE)|IR|muñeca|
ARI|Kedon Slovis (QB)|Q|sin motivo publicado|3 ene
ARI|Gardner Minshew II (QB)|IR|cirugía de codo|
ARI|James Conner (RB)|IR|pie|
ARI|Trey Benson (RB)|IR|rodilla|
ARI|Michael Wilson (WR)|IR|cuello|
ATL|Drake London (WR)|Q|conmoción|3 ene
ATL|Bijan Robinson (RB)|Q|rodilla|3 ene
ATL|Michael Penix Jr. (QB)|IR|hombro|
BUF|Dalton Kincaid (TE)|Q|cadera|3 ene
BUF|DJ Moore (WR)|Q|rodilla|3 ene
CAR|Darren Waller (TE)|Q|sin motivo publicado|3 ene
CAR|Xavier Legette (WR)|IR|rodilla|
CAR|Jaycee Horn (CB)|IR|cuádriceps|
CHI|Kyle Monangai (RB)|D|rodilla izquierda|3 ene
CHI|Cole Kmet (TE)|IR|rodilla|
CLE|Deshaun Watson (QB)|IR|rodilla|
DAL|CeeDee Lamb (WR)|Q|protocolo de conmoción|3 ene
DAL|Jake Ferguson (TE)|IR|rodilla|
DET|Jahmyr Gibbs (RB)|Q|contusión de cadera|3 ene
DET|Isiah Pacheco (RB)|Q|tobillo|3 ene
DET|Brian Branch (S)|Q|protocolo de conmoción|3 ene
DET|Jack Campbell (LB)|IR|cuello|
DET|Aidan Hutchinson (DE)|IR|rodilla|
GB|Tucker Kraft (TE)|IR|rodilla|
GB|Jayden Reed (WR)|IR|cuello|
GB|Edgerrin Cooper (LB)|IR|tendón de Aquiles|
HOU|Tank Dell (WR)|Q|sin motivo publicado|4 ene
HOU|David Montgomery (RB)|IR|pie|
HOU|Jayden Higgins (WR)|IR|sin motivo publicado|
IND|Sauce Gardner (CB)|IR|cuello|
IND|Alec Pierce (WR)|IR|talón|
JAX|Travis Hunter (WR)|Q|pulgar|2 ene
JAX|Brian Thomas Jr. (WR)|Q|isquiotibial|2 ene
JAX|Jessie Bates III (S)|Q|conmoción|2 ene
KC|Jared Wiley (TE)|IR|tobillo|
KC|Jalen Royals (WR)|IR|tobillo|"""
inj = lambda t: [dict(zip(("t","p","st","why","ret"), l.split("|"))) for l in t.splitlines()]
S = {"asof": "2026-12-30T08:20Z", "odds": O, "injuries": {"nba": {"at": "2026-12-29T22:14Z", "src": "espn-inj-nba", "teams": ["DET","NO","TOR","WSH","CHI","BOS","PHX","PHI","UTAH","NY","GS","HOU"], "rows": inj(NBAI)}, "nfl": {"at": "2026-12-29T16:00Z", "src": "espn-inj-nfl", "teams": ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND","JAX","KC"], "rows": inj(NFLI)}},
 "nba_finals": {"at": "2026-12-30T04:06Z", "src": "espn-sb", "rows": {"401910211":[112,111],"401910212":[102,79],"401910213":[120,118],"401910214":[115,99],"401910215":[104,123],"401910216":[116,104]}},
 "ligamx": {"torneo": "Apertura 2026 (17 jornadas)", "at": "2026-12-25T18:41Z", "src": "espn-mx-table", "table": [dict(zip(("n","g","e","p","gf","gc"), t)) for t in MXT], "fixtures": [dict(zip(("local","h","a","venue"), f)) for f in MXF], "fx_at": "2026-12-30T08:20Z", "fx_src": "espn-mx"},
 "sources": [
  {"id":"nflverse","n":"nflverse · nfldata","url":"https://github.com/nflverse/nfldata","at":"2026-12-30T08:17Z","c":"Calendario, resultados y líneas NFL 1999–2026; no indica de qué casa"},
  {"id":"hoopr","n":"sportsdataverse · hoopR","url":"https://github.com/sportsdataverse/hoopR-nba-data","at":"2026-12-29T16:32Z","c":"Box scores NBA 2018–2026 y líneas de cierre"},
  {"id":"fd","n":"football-data (espejo datahub)","url":"https://github.com/datasets/football-datasets","at":"2026-12-29T07:52Z","c":"Resultados, tiros, córners y tarjetas 2026-27"},
  {"id":"club","n":"Club Football Match Data","url":"https://github.com/xgabora/Club-Football-Match-Data-2000-2025","at":"2026-09-03T00:00Z","c":"165 mil partidos con cuotas 2012–2026"},
  {"id":"openfb","n":"openfootball","url":"https://github.com/openfootball/football.json","at":"2026-12-22T17:39Z","c":"Calendario de ligas europeas"},
  {"id":"intl","n":"International results","url":"https://github.com/martj42/international_results","at":"2026-11-17T00:00Z","c":"Selecciones desde 1872"},
  {"id":"espn-odds","n":"ESPN · momios DraftKings","url":"https://www.espn.com/nba/odds","at":"2026-12-30T07:09Z","c":"Líneas NBA del 30 dic; NFL leídas 29 dic 23:01 UTC"},
  {"id":"espn-sb","n":"ESPN · marcadores","url":"https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard?dates=20261230","at":"2026-12-30T04:06Z","c":"Premier League 30 dic y finales NBA 29 dic"},
  {"id":"espn-inj-nba","n":"ESPN · lesiones NBA","url":"https://www.espn.com/nba/injuries","at":"2026-12-29T22:14Z","c":"12 equipos que juegan el 30 dic"},
  {"id":"espn-inj-nfl","n":"ESPN · lesiones NFL","url":"https://www.espn.com/nfl/injuries","at":"2026-12-29T16:00Z","c":"Arizona a Kansas City; el resto no se capturó"},
  {"id":"espn-mx-table","n":"ESPN · tabla Liga MX","url":"https://site.api.espn.com/apis/v2/sports/soccer/mex.1/standings","at":"2026-12-25T18:41Z","c":"Apertura 2026 final"},
  {"id":"espn-mx","n":"ESPN México · calendario","url":"https://www.espn.com.mx/futbol/calendario/_/fecha/20270108/liga/mex.1","at":"2026-12-30T08:20Z","c":"Jornada del 8 al 10 ene 2027"}]}
(out/"snapshot.json").write_text(json.dumps(S, ensure_ascii=False, separators=(",",":")), encoding="utf-8"); print(len(O), "momios;", len(S["injuries"]["nba"]["rows"]), "lesiones NBA;", len(S["injuries"]["nfl"]["rows"]), "NFL")
