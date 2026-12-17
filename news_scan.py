"""Notícias automáticas da Beyond100: pesquisa na web, verifica e prepara 1 post por dia (cartão + legenda) para a fila normal.

Travas (sem aprovação humana, por isso são rígidas):
  - desligado por omissão: NEWS_ENABLED=1 (variável do GitHub, ou no admin > Definições);
  - no máximo NEWS_MAX_PER_DAY (1) por dia e uma pesquisa de NEWS_SCAN_HOURS em NEWS_SCAN_HOURS horas (20);
  - o código, e não a IA, confere as fontes: precisa de uma fonte oficial (ATP, WTA, ITF, Grand Slams...) ou de 2 meios de comunicação
    reconhecidos independentes; lesões e retiros exigem fonte oficial e pelo menos 2 fontes;
  - o acontecimento tem de ser dos últimos 3 dias; não repete jogadores já noticiados nos últimos 14 dias;
  - uma segunda chamada à IA, também com pesquisa web, volta a verificar cada afirmação; só publica se a resposta for 'pass';
  - as notícias têm SEMPRE foto licenciada de um dos jogadores (se não houver nenhuma, a história é recusada);
  - cartão e legenda só usam o texto verificado (sem inventar); as fontes ficam em news_log.json (visível no admin).
Uso: python news_scan.py out [--force] [--dry]
"""
import datetime
import json
import os
import re
import sys
import time
from urllib.parse import urlparse

import requests

import llm

import captions
from captions import API_URL, MODEL, _credit_check, _record

LOG = "news_log.json"
POSTS_FILE = "posts.json"
OFFICIAL = {"atptour.com", "wtatennis.com", "itftennis.com", "rolandgarros.com", "wimbledon.com", "usopen.org", "ausopen.com",
            "daviscup.com", "billiejeankingcup.com", "atpchallengertour.com", "olympics.com",
            # 11/11/2026: federações nacionais (fonte oficial para os seus jogadores)
            "fft.fr", "lta.org.uk", "usta.com", "tennis.com.au", "rfet.es", "federtennis.it", "dtb-tennis.de", "tennisportugal.pt",
            "cbt-tenis.com.br", "tenniscanada.com", "tennis.de", "tennis.nl", "tennisbelgium.be", "swisstennis.ch", "tennis.be"}
MAJOR = {"reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com", "lequipe.fr", "espn.com", "tennis.com",
         "skysports.com", "eurosport.com", "nytimes.com", "washingtonpost.com", "marca.com", "as.com", "tennismajors.com",
         # 11/11/2026: a lista era curta e recusava histórias verdadeiras (Hijikata d. Djokovic com ABC e Dawn, Tubello, Naná Silva)
         "abc.net.au", "cnn.com", "cnnbrasil.com.br", "independent.co.uk", "telegraph.co.uk", "elpais.com", "lemonde.fr", "lefigaro.fr",
         "gazzetta.it", "corrieredellosport.it", "mundodeportivo.com", "globo.com", "dawn.com", "theathletic.com", "nbcsports.com",
         "cbssports.com", "smh.com.au", "theage.com.au", "rtp.pt", "record.pt", "ojogo.pt", "abola.pt", "publico.pt", "francetvinfo.fr",
         "ubitennis.net", "ubitennis.com", "tennisnet.com", "puntodebreak.com", "tennisactu.net", "welovetennis.fr", "tennis365.com"}
CATS = {"comeback": "COMEBACK", "first_title": "FIRST TITLE", "ranking": "RISING", "retirement": "NEWS", "injury": "NEWS", "upset": "UPSET"}
SENSITIVE = {"retirement", "injury"}
TOOL = lambda n: {"type": "web_search_20250305", "name": "web_search", "max_uses": n}


def domain(url):
    h = (urlparse(url).hostname or "").lower()
    h = re.sub(r"^(www|m|amp)\.", "", h)
    parts = h.split(".")
    return ".".join(parts[-3:]) if len(parts) >= 3 and parts[-2] in ("co", "com", "net", "org", "gov", "edu", "ac") else ".".join(parts[-2:])


def source_ok(story):
    """Regra de fontes aplicada pelo código."""
    doms = {domain(u) for u in story.get("sources", []) if str(u).startswith("http")}
    off, maj = doms & OFFICIAL, doms & MAJOR
    if story.get("category") in SENSITIVE:
        return bool(off) and len(doms) >= 2
    return bool(off) or len(maj) >= 2


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def ask(system, user, searches, max_tokens=2500, model=None, feature="news"):
    model = model or MODEL
    key = llm.key()
    r = llm.post(API_URL, headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                      json={"model": model, "max_tokens": max_tokens, "system": system, "tools": [TOOL(searches)],
                            "messages": [{"role": "user", "content": user}]}, timeout=180)
    _credit_check(r)
    if r.status_code >= 400:
        print("Notícias: pesquisa indisponível:", r.status_code, r.text[:200].replace("\n", " "))
        return None
    j = r.json()
    _record(model, j.get("usage"), feature)
    text = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


RESEARCH = (
    "You are the news desk of Beyond100, a tennis account about players and tournaments beyond the top 100 (Challenger, ITF, WTA, ATP). "
    "Use web search (at most 3 searches) to find up to 2 genuinely newsworthy, VERIFIED stories from the last 48 hours in these categories: "
    "comeback (a return after a long absence or injury, or a first win back), first_title (a player's first title at a level), "
    "ranking (a player entering the top 100 or a big rise), upset (a surprising result with real context), "
    "retirement or injury (only when officially announced). Prefer players in the provided list, but any relevant story is welcome. "
    "Rules: the right person (check country/age; many players share names); every claim must be stated in your sources; official sources "
    "(atptour.com, wtatennis.com, itftennis.com, grand slam or tournament sites) are best, otherwise at least two independent major outlets; "
    "no rumours, opinions, predictions, personal-life details or health details beyond what is officially announced. "
    "Write in English, paraphrased (never copy sentences). headline: max 12 words, factual, no clickbait. summary: max 35 words, 1-2 sentences. "
    'Reply with JSON only: {"stories":[{"category":"comeback|first_title|ranking|upset|retirement|injury","headline":"...","summary":"...",'
    '"players":[{"name":"...","country":"..."}],"event_date":"YYYY-MM-DD","sources":["https://..."]}]}. If nothing solid, return {"stories":[]}.'
)
VERIFY = (
    "You are a strict fact-checker. You get a draft tennis news story (headline, summary, players, sources). Use web search (at most 3 searches) "
    "to check every claim independently: right person, right event, dates, numbers and wording. Reject anything unsupported, exaggerated, "
    "speculative, outdated (older than 3 days) or that reveals private details. Reply with JSON only: "
    '{"verdict":"pass|fail","problems":["..."]}. Use "pass" only if every claim is confirmed. '
    "If the input has official_rankings, those are the official ATP/WTA rankings: they are authoritative for ranking numbers, so a ranking "
    "claim that matches them is confirmed even if some media give a different number."
)


def data_ok(story):
    """16/12/2026 (Afonso): títulos, subidas no ranking e surpresas confirmados pelos NOSSOS dados (resultados e ranking oficial
    guardados) dispensam a regra das 2 fontes; basta 1 artigo. Lesões e retiros não (continuam a precisar de fonte oficial)."""
    import unicodedata
    plain = lambda t: "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower().strip()
    cat = story.get("category")
    if cat in SENSITIVE or not story.get("sources"):
        return False
    names = {plain(p.get("name")) for p in story.get("players") or [] if p.get("name")}
    if not names:
        return False
    cut = (datetime.date.today() - datetime.timedelta(days=4)).isoformat()
    res = [r for r in load("results.json", []) + load("archive.json", []) if (r.get("date") or "") >= cut and r.get("winner") in (1, 2)]
    won = [r for r in res if plain((r.get("p%d" % r["winner"]) or {}).get("name")) in names]
    if cat == "first_title":
        return any((r.get("round") or "").strip().lower() in ("final", "finals") for r in won)
    if cat == "upset":
        def gap(r):
            w, l = r["p%d" % r["winner"]], r["p%d" % (3 - r["winner"])]
            rw, rl = w.get("rank") or w.get("ranking"), l.get("rank") or l.get("ranking")
            return isinstance(rw, int) and isinstance(rl, int) and rw >= 2 * rl
        return any(gap(r) for r in won)
    if cat in ("ranking", "comeback"):
        nums = set(re.findall(r"\d+", (story.get("headline") or "") + " " + (story.get("summary") or "")))
        for line in official_ranks([p.get("name") for p in story.get("players") or []]):
            if set(re.findall(r"No\. (\d+)", line)) & nums:
                return True
    return False


def official_ranks(names):
    """11/11/2026: ranking oficial (ESPN, já guardado em espn_rank.json) dos jogadores da notícia, para a verificação não falhar
    quando os jornais não concordam (caso Dart: 83 vs 84)."""
    import unicodedata
    plain = lambda t: "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower().strip()
    er = load("espn_rank.json", {})
    want = {plain(n) for n in names}
    out = []
    for lg in ("atp", "wta"):
        upd = er.get(f"{lg}_upd") or ""
        for x in er.get(lg) or []:
            if plain(x.get("n")) in want:
                out.append(f'{x["n"]}: {lg.upper()} No. {x["r"]}' + (f' (previous No. {x["prev"]})' if x.get("prev") else "") + (f", ranking of {upd}" if upd else ""))
    return out


def find_photo(players):
    """Foto licenciada de um dos jogadores da notícia: (caminho, crédito, nome) ou None. Tenta a que já existe e, se não, procura uma livre."""
    try:
        import fetch_photos
    except Exception:
        return None
    try:                                              # 16/12/2026 (Afonso): quem nos autorizou usa a foto que publicou
        import authorised as _au
        for p in players:
            ph = _au.photo(p.get("name", ""), "tennis", repeat_days=0)
            if ph:
                return ph[0], ph[1], p["name"]
    except Exception as e:
        print("Notícias: fotos autorizadas falharam:", type(e).__name__)
    for p in players:
        name = p.get("name", "")
        if not name:
            continue
        try:
            key = fetch_photos.slug(name)
            path = os.path.join("photos", key + ".jpg")
            if not os.path.exists(path) and os.environ.get("FETCH_PHOTOS") == "1":
                path = fetch_photos.fetch_photo(name) or path
            if os.path.exists(path):
                credit = (load(os.path.join("photos", "credits.json"), {}) or {}).get(key + ".jpg")
                return path, credit, name
        except Exception as e:
            print("Notícias: foto de", name, "falhou:", type(e).__name__)
    return None


# ------------------------------------------------------------------ 1/12/2026: fontes gratuitas
# A pesquisa web paga (Anthropic) acabou com o crédito; a do Gemini não é gratuita. Agora: o código lê o Google News (RSS, grátis),
# junta os artigos por história e o Gemini (sem pesquisa) só escolhe e escreve a partir dos títulos e resumos que o código lhe dá.
# As fontes são as do código (domínio de cada artigo), não as que a IA diz.
GN = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
BING = "https://www.bing.com/news/search?q={q}&format=rss&setlang=en-US"
_DBG = []
TOPICS = ["first Challenger title", "ATP Challenger champion", "WTA 125 title", "ITF tennis title", "tennis first title career",
          "tennis comeback win", "tennis upset qualifier", "tennis retirement announces", "top 100 debut tennis ranking"]


def _rss(q, days=3):
    import html as _h
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    from urllib.parse import quote
    root, bing = None, False
    for url in (GN.format(q=quote(q + " when:%dd" % days)), BING.format(q=quote(q))):
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
                                                        "Accept-Language": "en-US,en;q=0.9"}, cookies={"CONSENT": "YES+"})
            root = ET.fromstring(r.content)
            bing = "bing.com" in url
            break
        except Exception as e:
            _DBG.append(f"{url[:30]} {getattr(r, 'status_code', '?')} {type(e).__name__}")
    if root is None:
        return []
    out = []
    cut = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    for it in root.iter("item"):
        src = it.find("source")
        site = (src.get("url") if src is not None else "") or ""
        if bing:                                        # Bing: a ligação já é o artigo; o meio vem do domínio
            lk = it.findtext("link") or ""
            m_ = re.search(r"[?&]url=([^&]+)", lk)
            from urllib.parse import unquote
            real = unquote(m_.group(1)) if m_ else lk
            site = "https://" + (urlparse(real).hostname or "")
            src = None
        title = (it.findtext("title") or "").strip()
        if src is not None and src.text and title.endswith(" - " + src.text):
            title = title[: -len(src.text) - 3]
        desc = re.sub(r"<[^>]+>", " ", _h.unescape(it.findtext("description") or ""))
        try:
            when = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        except Exception:
            when = ""
        if when and when < cut:
            continue
        out.append({"title": title, "site": site, "domain": domain(site), "outlet": (src.text if src is not None else "") or domain(site),
                    "date": when, "link": it.findtext("link") or "", "snippet": re.sub(r"\s+", " ", desc).strip()[:300]})
    return out


def gather(cand_names):
    """Artigos dos últimos 3 dias: temas gerais + os jogadores que acompanhámos (no máximo 12 nomes, para não abusar do serviço)."""
    qs = [f"tennis {t}" if "tennis" not in t else t for t in TOPICS] + [f'"{n}" tennis' for n in cand_names[:12]]
    arts, seen = [], set()
    for q in qs:
        for a in _rss(q):
            k = (a["title"].lower(), a["domain"])
            if a["title"] and k not in seen:
                seen.add(k)
                arts.append(a)
        time.sleep(1)
    return arts


def ask_free(system, payload, max_tokens=1500, feature="news"):
    """Gemini sem pesquisa web (gratuito). Devolve o JSON da resposta ou None."""
    llm.PRIORITY = "high"
    r = llm.post("", json={"model": "gemini", "max_tokens": max_tokens, "system": system, "_feature": feature,
                           "messages": [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]}, timeout=120)
    if r.status_code >= 400:
        print("Notícias: IA indisponível:", r.status_code)
        return None
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


PICK = (
    "You are the news desk of Beyond100, a tennis account about players and tournaments beyond the top 100 (Challenger, ITF, WTA 125, ATP). "
    "You get a numbered list of recent news ARTICLES (title, outlet, date, snippet). You cannot browse: use ONLY what these articles say. "
    "Pick up to 2 genuinely newsworthy stories in these categories: comeback, first_title, ranking (entering the top 100 or a big rise), "
    "upset, retirement or injury (only if officially announced). For each story list the numbers of ALL the articles that report it. "
    "Every claim in your headline and summary must be stated in those articles' titles or snippets; no extra facts, no numbers that are not there. "
    "Right person: check the name carefully. Write in English, paraphrased. headline: max 12 words, factual. summary: max 35 words. "
    'Reply with JSON only: {"stories":[{"category":"comeback|first_title|ranking|upset|retirement|injury","headline":"...","summary":"...",'
    '"players":[{"name":"...","country":"..."}],"event_date":"YYYY-MM-DD","articles":[1,4]}]}. If nothing solid, return {"stories":[]}.'
)
CHECK = (
    "You are a strict fact-checker. You get a draft tennis news story and the ONLY articles you may rely on (title, outlet, snippet). "
    "Check every claim of the headline and summary against those articles: right person, event, round, numbers and wording. "
    "Anything not clearly stated in them is a failure. Reply with JSON only: {\"verdict\":\"pass|fail\",\"problems\":[\"...\"]}. "
    "If the input has official_rankings, they are authoritative for ranking numbers."
)


def candidates(limit=30):
    """Jogadores que acompanhámos nos últimos 3 dias (só para orientar a pesquisa)."""
    res = load("results.json", [])
    cut = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    out, seen = [], set()
    for r in reversed(res if isinstance(res, list) else []):
        if (r.get("date") or "") < cut or r.get("q"):
            continue
        for k in ("p1", "p2"):
            p = r.get(k) or {}
            n = p.get("name")
            if n and n not in seen:
                seen.add(n)
                out.append(f"{n} ({p.get('country') or '?'}, rank {p.get('rank') or '?'}) - {r.get('tournament', '')}")
        if len(out) >= limit:
            break
    return out[:limit]


def main():
    out_dir = next((a for a in sys.argv[1:] if not a.startswith("--")), "out")
    force, dry = "--force" in sys.argv, "--dry" in sys.argv
    if os.environ.get("NEWS_ENABLED", "0").strip().lower() not in ("1", "true", "yes", "on") and not force:
        print("Notícias: desligadas (NEWS_ENABLED=1 para ligar).")
        return 0
    if not llm.key():
        print("Notícias: sem chave de IA (GEMINI_API_KEY ou ANTHROPIC_API_KEY).")
        return 0
    log = load(LOG, {"items": []})
    today = datetime.date.today().isoformat()
    try:
        max_day = int(os.environ.get("NEWS_MAX_PER_DAY") or 1)
        gap_h = float(os.environ.get("NEWS_SCAN_HOURS") or 24)
    except ValueError:
        max_day, gap_h = 1, 24
    reserve = log.get("reserve")                    # 17/12/2026 (Afonso): 2.ª notícia boa guardada para o dia seguinte
    try:
        use_res = bool(reserve) and (datetime.date.today() - datetime.date.fromisoformat(reserve.get("event_date", ""))).days <= 3
    except ValueError:
        use_res = False
    if reserve and not use_res:
        log.pop("reserve", None)
    chosen = None
    if not force:
        if sum(1 for i in log["items"] if i.get("date") == today and i.get("status") == "posted") >= max_day:
            print("Notícias: já houve notícia hoje.")
            return 0
        if not use_res and time.time() - log.get("last_scan", 0) < gap_h * 3600:
            print("Notícias: pesquisa feita há pouco, salto.")
            return 0
    if use_res:
        chosen = log.pop("reserve")
        print(f"Notícias: publica a notícia guardada de ontem ({chosen.get('headline', '')[:60]}).")
    else:
        log["last_scan"] = time.time()
        cand = candidates()
        arts = gather([c.split(" (")[0] for c in cand])
        print(f"Notícias: {len(arts)} artigos (Google News / Bing, últimos 3 dias)." + (f" Falhas: {len(_DBG)} ({_DBG[0]})" if _DBG else ""))
        if not arts:
            json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1) if not dry else None
            return 0
        arts = arts[:120]
        res = ask_free(PICK, {"players_we_tracked": cand, "articles": [{"n": i + 1, "title": a["title"], "outlet": a["outlet"], "date": a["date"],
                                                                         "snippet": a["snippet"]} for i, a in enumerate(arts)]}, feature="news-search")
        stories = (res or {}).get("stories") or []
        for st in stories:                                 # as fontes vêm do código (domínio de cada artigo), nunca do texto da IA
            idx = [i for i in (st.get("articles") or []) if isinstance(i, int) and 1 <= i <= len(arts)]
            st["_arts"] = [arts[i - 1] for i in idx]
            st["sources"] = [a["site"] for a in st["_arts"] if a["site"]]
            st["links"] = [a["link"] for a in st["_arts"]]
        print(f"Notícias: {len(stories)} candidatas.")
        recent = {n.lower() for i in log["items"] if i.get("date", "") >= (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
                  for n in i.get("players", [])}
        for st in stories:
            why = ""
            cat, head, summ = st.get("category"), (st.get("headline") or "").strip(), (st.get("summary") or "").strip()
            names = [p.get("name", "") for p in st.get("players", []) if p.get("name")]
            try:
                age = (datetime.date.today() - datetime.date.fromisoformat(st.get("event_date", ""))).days
            except ValueError:
                age = 99
            if cat not in CATS or not head or not summ or not names:
                why = "dados incompletos"
            elif len(head.split()) > 16 or len(summ.split()) > 45:
                why = "texto demasiado longo"
            elif age > 3 or age < 0:
                why = "fora dos últimos 3 dias"
            elif not (source_ok(st) or data_ok(st)):
                why = "fontes insuficientes (precisa de fonte oficial ou 2 meios reconhecidos; lesões/retiros: oficial + 2)"
            elif any(n.lower() in recent for n in names):
                why = "jogador já noticiado nos últimos 14 dias"
            else:
                ph = find_photo(st.get("players", []))
                if not ph:
                    why = "sem foto licenciada de nenhum dos jogadores (as notícias têm sempre foto)"
                    try:                                  # autorizado sem foto guardada: pede-a; a notícia volta a ser vista na próxima pesquisa
                        import authorised as _au
                        for n in names:
                            if _au.entry(n, "tennis"):
                                _au.need_photo(f"news-{re.sub(r'[^a-z0-9]+', '-', n.lower())}", n, "tennis")
                                why = "à espera da foto do jogador autorizado (pedida)"
                                break
                    except Exception:
                        pass
                else:
                    st["_photo"] = ph
            if why:
                print(f"Notícia recusada ({head[:60]}): {why}. Fontes: {sorted({domain(u) for u in st.get('sources', [])})} · {cat} · {names}")
                log["items"].append({"date": today, "status": "rejected", "reason": why, "headline": head, "category": cat, "players": names, "sources": st.get("links") or st.get("sources", [])})
                continue
            vin = {"headline": head, "summary": summ, "players": st.get("players"),
                   "articles": [{"title": a["title"], "outlet": a["outlet"], "date": a["date"], "snippet": a["snippet"]} for a in st["_arts"]]}
            orank = official_ranks(names)
            if orank:
                vin["official_rankings"] = orank
            _txt = json.dumps(vin["articles"], ensure_ascii=False) + " " + " ".join(orank)
            _bad = [n for n in re.findall(r"\d+", head + " " + summ) if n not in set(re.findall(r"\d+", _txt)) | {time.strftime("%Y")}]
            v = {"verdict": "fail", "problems": [f"números que não estão nos artigos: {_bad[:4]}"]} if _bad else (ask_free(CHECK, vin, 800, feature="news-verify") or {})
            if v.get("verdict") != "pass":
                why = "verificação falhou: " + "; ".join(v.get("problems") or ["sem resposta"])[:200]
                print(f"Notícia recusada ({head[:60]}): {why}")
                log["items"].append({"date": today, "status": "rejected", "reason": why, "headline": head, "category": cat, "players": names, "sources": st.get("links") or st.get("sources", [])})
                continue
            if chosen is None:
                chosen = st
                continue
            if not {x.lower() for x in names} & {p.get("name", "").lower() for p in chosen.get("players", [])}:
                log["reserve"] = st                        # passa tudo: sai amanhã (se ainda tiver menos de 3 dias)
                print(f"Notícias: notícia guardada para amanhã ({head[:60]}).")
            break
    if not chosen:
        json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1) if not dry else None
        print("Notícias: nada para publicar hoje.")
        return 0
    names = [p["name"] for p in chosen["players"] if p.get("name")]
    host_names = {"atptour.com": "ATP Tour", "wtatennis.com": "WTA", "itftennis.com": "ITF", "reuters.com": "Reuters", "apnews.com": "AP",
                  "bbc.com": "BBC", "bbc.co.uk": "BBC", "theguardian.com": "The Guardian", "lequipe.fr": "L'Équipe", "espn.com": "ESPN",
                  "tennis.com": "Tennis.com", "skysports.com": "Sky Sports", "eurosport.com": "Eurosport"}
    doms = []
    for u in chosen["sources"]:
        d_ = domain(u)
        if d_ not in doms:
            doms.append(d_)
    src_names = [host_names.get(x, x) for x in doms if x in OFFICIAL | MAJOR][:3]
    photo, credit, photo_name = chosen["_photo"]
    names = [photo_name] + [n for n in names if n != photo_name]
    slug = re.sub(r"[^a-z0-9]+", "-", names[0].lower()).strip("-")[:30]
    pid = f"news-{today}-{slug}"
    pdir = os.path.join(out_dir, "post")
    os.makedirs(pdir, exist_ok=True)
    png = os.path.join(pdir, pid + ".png")
    import news_card
    news_card.render_news({"badge": CATS[chosen["category"]], "headline": chosen["headline"], "summary": chosen["summary"],
                           "source": " · ".join(src_names), "photo": photo, "photo_credit": credit}, png)
    facts = {"category": chosen["category"], "headline": chosen["headline"], "summary": chosen["summary"],
             "players": [p for p in chosen["players"] if p.get("name")], "source_names": src_names}
    captions.save_caption(png, "news", facts)
    captions.tag_players(png, names)                  # 16/12/2026 (Afonso): os atletas são sempre marcados
    print("Notícia pronta:", png, "| fontes:", ", ".join(doms))
    if dry:
        return 0
    posts = load(POSTS_FILE, {})
    posts.setdefault(today, []).append({"id": pid, "score": 99, "reasons": ["news"], "file": pid + ".png"})
    json.dump(posts, open(POSTS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    log["items"].append({"date": today, "status": "posted", "headline": chosen["headline"], "summary": chosen["summary"], "category": chosen["category"],
                         "players": names, "sources": chosen.get("links") or chosen["sources"], "post": pid})
    log["items"] = log["items"][-120:]
    json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
