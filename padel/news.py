"""Notícias automáticas do padel (decisão do Afonso, 17/12/2026), com as mesmas travas das do ténis (news_scan.py):
Google News / Bing (grátis) → o Gemini gratuito só escolhe e escreve a partir dos artigos → o código confere as fontes
(fonte oficial ou 2 meios reconhecidos; ou, para títulos e subidas no ranking, os NOSSOS dados + 1 artigo) → 2.ª verificação
→ cartão com foto (autorizado > própria > Red Bull Content Pool) → fila do padel. Máx. 1 por dia; pesquisa de 24 em 24 h.
Só os jogadores da notícia são marcados. Fotos do RBCP: legenda sem IA e com o crédito e as marcações do RBCP (termos).
Uso: python -m padel.news [--force] [--dry]"""
import datetime
import json
import os
import re
import sys
import time

import news_scan as ns
from padel import fetch, posts

LOG = os.path.join(posts.DATA, "news_log.json")
OFFICIAL = {"premierpadel.com", "padelfip.com", "fip.padel", "a1padel.com", "upr.padel", "padelfederacion.es", "fedpadel.pt"}
MAJOR = {"marca.com", "as.com", "mundodeportivo.com", "sport.es", "elmundo.es", "abc.es", "elpais.com", "ole.com.ar", "clarin.com",
         "lanacion.com.ar", "record.pt", "abola.pt", "ojogo.pt", "lequipe.fr", "gazzetta.it", "reuters.com", "apnews.com", "bbc.com",
         "bbc.co.uk", "espn.com", "eurosport.com", "theguardian.com", "padelspain.net", "padelmagazine.fr", "padelful.com",
         "padel-magazine.co.uk", "europapress.es", "efe.com", "20minutos.es", "elconfidencial.com"}
TOPICS = ["Premier Padel", "padel champions", "FIP padel title", "padel ranking", "padel new pair", "padel injury", "padel retirement"]
PICK = ns.PICK.replace("a tennis account about players and tournaments beyond the top 100 (Challenger, ITF, WTA 125, ATP)",
                       "a padel account covering every draw of Premier Padel and the FIP Tour, beyond the big names").replace(
                       "entering the top 100 or a big rise", "a big rise or entering the top 10/20")
CHECK = ns.CHECK.replace("tennis news story", "padel news story")
CATS = ns.CATS


def plain(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower().strip()


def source_ok(st):
    doms = {ns.domain(u) for u in st.get("sources", []) if str(u).startswith("http")}
    off, maj = doms & OFFICIAL, doms & MAJOR
    if st.get("category") in ns.SENSITIVE:
        return bool(off) and len(doms) >= 2
    return bool(off) or len(maj) >= 2


def _players():
    return {plain(p.get("name")): p for p in fetch.load("players.json", {}).values() if p.get("name")}


def data_ok(st, matches):
    """Títulos e subidas no ranking confirmados pelos nossos dados (jogos e ranking oficial da Padel API) + pelo menos 1 artigo."""
    cat = st.get("category")
    if cat in ns.SENSITIVE or not st.get("sources"):
        return False
    names = {plain(p.get("name")) for p in st.get("players") or [] if p.get("name")}
    if not names:
        return False
    cut = (datetime.date.today() - datetime.timedelta(days=4)).isoformat()
    if cat in ("first_title", "upset"):
        for m in matches:
            if (m.get("played_at") or "")[:10] < cut or m.get("winner") not in ("team_1", "team_2"):
                continue
            if not any(plain(p.get("name")) in names for p in posts.team(m, m["winner"])):
                continue
            if cat == "first_title" and "final" in str(m.get("round_name") or m.get("round") or "").lower():
                return True
            if cat == "upset":
                return True
        return False
    if cat in ("ranking", "comeback"):
        nums = set(re.findall(r"\d+", (st.get("headline") or "") + " " + (st.get("summary") or "")))
        pl = _players()
        return any(str((pl.get(n) or {}).get("ranking") or "") in nums for n in names)
    return False


def find_photo(names, matches):
    """(path, crédito, nome, rbcp_id|None): autorizado → foto própria → Red Bull Content Pool. Nada → None."""
    import authorised as au
    for n in names:
        ph = au.photo(n, "padel", repeat_days=0)
        if ph:
            return ph[0], ph[1], n, None
    pl = _players()
    for n in names:
        p = pl.get(plain(n))
        if not p:
            continue
        ph = posts.best_photo([p])
        if ph and ph.get("path"):
            return ph["path"], ph.get("credit"), n, ph.get("rbcp")
    return None


def candidates(matches, limit=30):
    cut = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    out, seen = [], set()
    for m in sorted(matches, key=lambda m: m.get("played_at") or "", reverse=True):
        if (m.get("played_at") or "")[:10] < cut:
            continue
        for t in ("team_1", "team_2"):
            for p in posts.team(m, t):
                n = p.get("name")
                if n and n not in seen:
                    seen.add(n)
                    out.append(n)
        if len(out) >= limit:
            break
    return out[:limit]


def main():
    force, dry = "--force" in sys.argv, "--dry" in sys.argv
    if os.environ.get("NEWS_ENABLED", "0").strip().lower() not in ("1", "true", "yes", "on") and not force:
        print("Padel notícias: desligadas (NEWS_ENABLED).")
        return 0
    import llm
    if not llm.key():
        print("Padel notícias: sem chave de IA.")
        return 0
    log = ns.load(LOG, {"items": []})
    today = datetime.date.today().isoformat()
    reserve = log.get("reserve")                    # 17/12/2026 (Afonso): 2.ª notícia boa guardada para o dia seguinte
    try:
        use_res = bool(reserve) and (datetime.date.today() - datetime.date.fromisoformat(reserve.get("event_date", ""))).days <= 3
    except ValueError:
        use_res = False
    if reserve and not use_res:
        log.pop("reserve", None)
    chosen = None
    if not force:
        if any(i.get("date") == today and i.get("status") == "posted" for i in log["items"]):
            print("Padel notícias: já houve notícia hoje.")
            return 0
        if not use_res and time.time() - log.get("last_scan", 0) < float(os.environ.get("NEWS_SCAN_HOURS") or 24) * 3600:
            print("Padel notícias: pesquisa feita há pouco, salto.")
            return 0
    if use_res:
        chosen = log.pop("reserve")
        print(f"Padel notícias: publica a notícia guardada de ontem ({chosen.get('headline', '')[:60]}).")
    else:
        log["last_scan"] = time.time()
        matches = list(fetch.load_matches().values())
        cand = candidates(matches)
        qs = list(TOPICS) + [f'"{n}" padel' for n in cand[:10]]
        arts, seen = [], set()
        for q in qs:
            for a in ns._rss(q):
                k = (a["title"].lower(), a["domain"])
                if a["title"] and k not in seen:
                    seen.add(k)
                    arts.append(a)
            time.sleep(1)
        print(f"Padel notícias: {len(arts)} artigos.")
        save = lambda: (json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1) if not dry else None)
        if not arts:
            save()
            return 0
        arts = arts[:120]
        res = ns.ask_free(PICK, {"players_we_tracked": cand, "articles": [{"n": i + 1, "title": a["title"], "outlet": a["outlet"], "date": a["date"],
                                                                            "snippet": a["snippet"]} for i, a in enumerate(arts)]}, feature="padel-news")
        stories = (res or {}).get("stories") or []
        recent = {plain(n) for i in log["items"] if i.get("date", "") >= (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
                  for n in i.get("players", [])}
        for st in stories:
            idx = [i for i in (st.get("articles") or []) if isinstance(i, int) and 1 <= i <= len(arts)]
            st["_arts"] = [arts[i - 1] for i in idx]
            st["sources"] = [a["site"] for a in st["_arts"] if a["site"]]
            cat, head, summ = st.get("category"), (st.get("headline") or "").strip(), (st.get("summary") or "").strip()
            names = [p.get("name", "") for p in st.get("players", []) if p.get("name")]
            try:
                age = (datetime.date.today() - datetime.date.fromisoformat(st.get("event_date", ""))).days
            except ValueError:
                age = 99
            why = ""
            if cat not in CATS or not head or not summ or not names:
                why = "dados incompletos"
            elif len(head.split()) > 16 or len(summ.split()) > 45:
                why = "texto demasiado longo"
            elif age > 3 or age < 0:
                why = "fora dos últimos 3 dias"
            elif not (source_ok(st) or data_ok(st, matches)):
                why = "fontes insuficientes (fonte oficial, 2 meios reconhecidos, ou os nossos dados + 1 artigo)"
            elif any(plain(n) in recent for n in names):
                why = "jogador já noticiado nos últimos 14 dias"
            else:
                ph = find_photo(names, matches)
                if not ph:
                    why = "sem foto de nenhum dos jogadores (as notícias têm sempre foto)"
                else:
                    st["_photo"] = ph
            if not why:
                vin = {"headline": head, "summary": summ, "players": st.get("players"),
                       "articles": [{"title": a["title"], "outlet": a["outlet"], "date": a["date"], "snippet": a["snippet"]} for a in st["_arts"]]}
                txt = json.dumps(vin["articles"], ensure_ascii=False)
                bad = [n for n in re.findall(r"\d+", head + " " + summ) if n not in set(re.findall(r"\d+", txt)) | {time.strftime("%Y")}]
                v = {"verdict": "fail", "problems": [f"números que não estão nos artigos: {bad[:4]}"]} if bad else (ns.ask_free(CHECK, vin, 800, feature="padel-news-verify") or {})
                if v.get("verdict") != "pass":
                    why = "verificação falhou: " + "; ".join(v.get("problems") or ["sem resposta"])[:200]
            if why:
                print(f"Padel notícia recusada ({head[:60]}): {why}")
                log["items"].append({"date": today, "status": "rejected", "reason": why, "headline": head, "category": cat, "players": names,
                                     "sources": [a["link"] for a in st["_arts"]]})
                continue
            if chosen is None:
                chosen = st
                continue
            if not {x.lower() for x in names} & {p.get("name", "").lower() for p in chosen.get("players", [])}:
                log["reserve"] = st                        # passa tudo: sai amanhã (se ainda tiver menos de 3 dias)
                print(f"Padel notícias: notícia guardada para amanhã ({head[:60]}).")
            break
    if not chosen:
        save()
        print("Padel notícias: nada para publicar hoje.")
        return 0
    photo, credit, pname, rbcp_id = chosen["_photo"]
    names = [pname] + [p["name"] for p in chosen["players"] if p.get("name") and p["name"] != pname]
    doms = []
    for u in chosen["sources"]:
        if ns.domain(u) not in doms:
            doms.append(ns.domain(u))
    src = [x for x in doms if x in OFFICIAL | MAJOR][:3] or doms[:2]
    slug = re.sub(r"[^a-z0-9]+", "-", plain(names[0])).strip("-")[:30]
    pid = f"news-{today}-{slug}"
    fn = f"padel-{pid}.jpg"
    os.makedirs(posts.POSTS_DIR, exist_ok=True)
    import news_card
    from padel import cards
    keep = (news_card.GREEN, news_card.DEEP, news_card.BRAND, getattr(news_card, "WORD", "BEYOND100"))
    try:
        news_card.GREEN, news_card.DEEP, news_card.BRAND, news_card.WORD = cards.BLUE, (6, 24, 42), "@beyond100.padel", "BEYOND PADEL"
        out = os.path.join(posts.POSTS_DIR, fn.replace(".jpg", ".png"))
        news_card.render_news({"badge": CATS[chosen["category"]], "headline": chosen["headline"], "summary": chosen["summary"],
                               "source": " · ".join(src), "photo": photo, "photo_credit": credit}, out)
    finally:
        news_card.GREEN, news_card.DEEP, news_card.BRAND, news_card.WORD = keep
    from PIL import Image
    Image.open(out).convert("RGB").save(os.path.join(posts.POSTS_DIR, fn), quality=93)
    os.remove(out)
    print("Padel notícia pronta:", fn, "| fontes:", ", ".join(doms))
    if dry:
        return 0
    q = posts.qload()
    if not any(e["id"] == pid for e in q["queue"]):
        e = {"id": pid, "kind": "news", "score": 9, "created": time.time(), "image": fn, "sent": False,
             "facts": {"headline": chosen["headline"], "summary": chosen["summary"], "source_names": src,
                       "winners": [{"name": n} for n in names]}}                       # 'winners' = quem é marcado
        if rbcp_id:
            e["rbcp"] = [rbcp_id]
        q["queue"].append(e)
        posts.qsave(q)
    log["items"].append({"date": today, "status": "posted", "headline": chosen["headline"], "category": chosen["category"],
                         "players": names, "sources": [a["link"] for a in chosen["_arts"]], "post": pid})
    log["items"] = log["items"][-120:]
    save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
