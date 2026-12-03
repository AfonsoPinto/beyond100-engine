import requests, json, re, unicodedata
q = """SELECT ?p ?pLabel ?ig WHERE { ?p wdt:P106 ?occ . ?occ rdfs:label "padel player"@en . ?p wdt:P2003 ?ig .
SERVICE wikibase:label { bd:serviceParam wikibase:language "en,es,pt,it,fr". } }"""
r = requests.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"}, headers={"User-Agent": "beyond100-bot/1.0 (beyond100tennis.com)"}, timeout=60)
rows = r.json()["results"]["bindings"]
print("wikidata: jogadores de padel com instagram:", len(rows))
n = lambda s: re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()).strip()
pl = json.load(open("_data/padel/data/players.json"))
ours = {}
for p in pl.values():
    if isinstance(p, dict) and p.get("name"):
        ours.setdefault(n(p["name"]), []).append(p)
hit = [x for x in rows if len(ours.get(n(x["pLabel"]["value"]), [])) == 1]
print("batem certo com o nosso nome completo (único):", len(hit))
