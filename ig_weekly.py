"""Tarefa semanal do Instagram pela API oficial da Meta (3/12/2026). Sem Claude, sem browser.

1) Estatísticas de cada publicação dos últimos 60 dias das duas contas -> ig_insights.json
   (hora em Lisboa, tipo, visualizações, alcance, interações, guardados, partilhas) e um resumo por hora no registo.
2) Perfis de Instagram dos jogadores: lê as legendas recentes das contas oficiais (business discovery) e junta a
   handles.json os pares "nome do jogador -> @perfil" que batem certo com os nossos resultados (nunca altera os que lá estão).
"""
import datetime as dt
import json
import os
import re
import statistics
import sys
import unicodedata

import ig_api

INSIGHTS = "ig_insights.json"
HANDLES = "handles.json"
SOURCES = {"tennis": ["atpchallenger", "worldtennis_tour", "wta"], "padel": ["premierpadel", "padelfip"]}   # 13/12/2026: mais fontes, corre todos os dias
PADEL_HANDLES = "padel/data/handles.json"
SKIP = re.compile(r"open|challenger|tennis|tenis|tour|federa|fed|cup|atp|wta|itf|usta|club|official_?$|^_|tv$|sport", re.I)


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _n(s):
    return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def insights(account):
    uid = ig_api.user_id(account)
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)
    rows, after = [], None
    from zoneinfo import ZoneInfo
    lis = ZoneInfo("Europe/Lisbon")
    while len(rows) < 300:
        p = {"fields": "id,timestamp,media_type,media_product_type,permalink,caption", "limit": 50}
        if after:
            p["after"] = after
        d = ig_api._req("GET", f"{uid}/media", account, **p)
        stop = False
        for m in d.get("data") or []:
            ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
            if ts < since:
                stop = True
                break
            try:
                ins = ig_api._req("GET", f"{m['id']}/insights", account, metric="views,reach,total_interactions,saved,shares")
                val = {x["name"]: (x.get("values") or [{}])[0].get("value") for x in ins.get("data") or []}
            except ig_api.IGError:
                val = {}
            try:                                 # 8/12/2026: seguidores e visitas ao perfil por post (pedido à parte: se a Meta
                ex = ig_api._req("GET", f"{m['id']}/insights", account, metric="follows,profile_visits")   # recusar, o resto fica)
                val.update({x["name"]: (x.get("values") or [{}])[0].get("value") for x in ex.get("data") or []})
            except ig_api.IGError:
                pass
            t = ts.astimezone(lis)
            rows.append({"id": m["id"], "when": t.strftime("%Y-%m-%d %H:%M"), "hour": t.hour, "weekday": t.strftime("%a"),
                         "type": m.get("media_product_type") or m.get("media_type"), "media_type": m.get("media_type"),
                         "caption": (m.get("caption") or "")[:120], "permalink": m.get("permalink"), **val})
        after = (d.get("paging") or {}).get("cursors", {}).get("after")
        if stop or not after or not (d.get("paging") or {}).get("next"):
            break
    by = {}
    for r in rows:
        if isinstance(r.get("views"), (int, float)):
            by.setdefault(r["hour"], []).append(r["views"])
    print(f"Instagram {account}: {len(rows)} publicações (60 dias).")
    for h in sorted(by):
        print(f"  {h:02d}h: {len(by[h]):3d} posts · visualizações mediana {statistics.median(by[h]):.0f}")
    return rows


def handles_from(account, source, names, skip=None):
    """Legendas recentes da conta oficial -> {nome nos nossos dados: @perfil}. Só quando o @ contém o apelido do jogador citado.
    names: lista de nomes (apelido = última palavra) ou {nome: apelido} (padel: o apelido curto da API)."""
    uid = ig_api.user_id(account)
    d = ig_api._req("GET", uid, account, fields=f"business_discovery.username({source}){{media.limit(80){{caption}}}}")
    caps = [m.get("caption") or "" for m in ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []]
    print(f"Perfis ({source}): {len(caps)} legendas lidas.")
    by_last = {}
    pairs = names.items() if isinstance(names, dict) else ((nm, (_n(nm).split() or [""])[-1]) for nm in names)
    for nm, last in pairs:
        last = _n(last).replace(" ", "")
        if len(last) >= 4:
            by_last.setdefault(last, set()).add(nm)
    found = {}
    for c in caps:
        for h in set(re.findall(r"@([A-Za-z0-9._]{2,30})", c)):
            if SKIP.search(h) or (skip and skip.search(h)):
                continue
            hn = _n(h.replace(".", " ").replace("_", " ")).replace(" ", "")
            cands = {nm for last, ns in by_last.items() if last in hn and last in _n(c).replace(" ", "") for nm in ns}
            cands = {nm for nm in cands if _n(nm) in _n(c) or _n(nm).split()[-1] in _n(c) or isinstance(names, dict)}
            if len(cands) == 1:
                found[cands.pop()] = "@" + h
    return found


def padel_wikidata(names):
    """Jogadores de padel na Wikidata (profissão "padel player") com perfil de Instagram e o nome completo igual ao nosso (e único)."""
    import requests
    q = ("SELECT ?pLabel ?ig WHERE { ?p wdt:P106 ?occ . ?occ rdfs:label \"padel player\"@en . ?p wdt:P2003 ?ig . "
         "SERVICE wikibase:label { bd:serviceParam wikibase:language \"en,es,pt,it,fr\". } }")
    r = requests.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"},
                     headers={"User-Agent": "beyond100-bot/1.0 (beyond100tennis.com)"}, timeout=60)
    ours = {}
    for nm in names:
        ours.setdefault(_n(nm), []).append(nm)
    out = {}
    for x in r.json()["results"]["bindings"]:
        m = ours.get(_n(x["pLabel"]["value"])) or []
        ig = x["ig"]["value"].strip().lstrip("@")
        if len(m) == 1 and re.fullmatch(r"[A-Za-z0-9._]{1,30}", ig):
            out[m[0]] = "@" + ig
    return out


def main():
    out = _load(INSIGHTS, {})
    for acc in ("tennis", "padel"):
        if not ig_api._tok(acc):
            continue
        try:
            rows = insights(acc)
        except ig_api.IGError as e:
            print(f"Instagram {acc}: estatísticas falharam ({e})")
            continue
        # 14/12/2026: a 14/12 às 05:23 a Meta devolveu 0 em todas as publicações (às 22:50 já dava os números certos) e o
        # relatório semanal saiu todo a zeros. Uma resposta a zeros nunca apaga números que já tínhamos.
        old = {r.get("id"): r for r in out.get(acc) or [] if isinstance(r, dict)}
        zeros = sum(1 for r in rows if not r.get("views"))
        if rows and zeros / len(rows) > 0.8 and any((o.get("views") or 0) > 0 for o in old.values()):
            print(f"Instagram {acc}: {zeros}/{len(rows)} publicações a 0 (falha da Meta?): mantenho os números anteriores.")
            for r in rows:
                o = old.get(r.get("id"))
                if o and not r.get("views"):
                    r.update({k: o.get(k) for k in ("views", "reach", "total_interactions", "saved", "shares", "follows", "profile_visits") if k in o})
        out[acc] = rows
        try:                                     # seguidores da conta (14/12/2026, para o relatório semanal)
            f = ig_api._req("GET", ig_api.user_id(acc), acc, fields="followers_count")
            hist = out.setdefault("followers", {}).setdefault(acc, {})
            hist[dt.date.today().isoformat()] = f.get("followers_count")
            for k in sorted(hist)[:-120]:
                hist.pop(k)
        except ig_api.IGError:
            pass
    out["updated"] = dt.datetime.now(dt.timezone.utc).isoformat()[:16]
    json.dump(out, open(INSIGHTS, "w", encoding="utf-8"), indent=1)

    if ig_api._tok("tennis"):
        names = set()
        for r in _load("results.json", []):
            for k in ("p1", "p2"):
                names.add((r.get(k) or {}).get("name") or "")
        h = _load(HANDLES, {})
        known = {_n(k) for k in h if not k.startswith("_")}
        new = {}
        for src in SOURCES["tennis"]:
            try:
                new.update({k: v for k, v in handles_from("tennis", src, names - {""}).items() if _n(k) not in known})
            except ig_api.IGError as e:
                print(f"Perfis ({src}): falhou ({e})")
        if new:
            h.update(new)
            json.dump(h, open(HANDLES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"Perfis de jogadores: {len(new)} novos ({', '.join(sorted(new)[:8])}{'…' if len(new) > 8 else ''}).")
    tok = "padel" if ig_api._tok("padel") else ("tennis" if ig_api._tok("tennis") else None)
    if tok and os.path.exists(os.path.dirname(PADEL_HANDLES)):
        pl = _load("padel/data/players.json", {})
        names = {p["name"]: p.get("short_name") or p["name"].split()[-1] for p in pl.values() if isinstance(p, dict) and p.get("name")}
        h = _load(PADEL_HANDLES, {"_como_usar": "Nome do jogador de padel (como na API) -> perfil de Instagram. Só perfis confirmados.",
                                  "_fonte": "Legendas da conta oficial @premierpadel (nome + o @ que a conta usa)."})
        known = {_n(k) for k in h if not k.startswith("_")}
        new = {}
        for src in SOURCES["padel"]:
            try:
                new.update({k: v for k, v in handles_from(tok, src, names, re.compile(r"padel|premier|fip|world|redbull|qatar", re.I)).items()
                            if _n(k) not in known})
            except ig_api.IGError as e:
                print(f"Perfis ({src}): falhou ({e})")
        try:                                               # as contas oficiais de padel não põem @ nas legendas: Wikidata
            new.update({k: v for k, v in padel_wikidata(names).items() if _n(k) not in known and k not in new})
        except Exception as e:
            print(f"Perfis de padel (Wikidata): falhou ({type(e).__name__})")
        h.update(new)
        json.dump(h, open(PADEL_HANDLES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"Perfis de padel: {len(new)} novos ({len([k for k in h if not k.startswith('_')])} no total).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
