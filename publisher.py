"""Publicação automática no Instagram, em dois passos:

  python publisher.py prepare   -> converte os cartões novos (out/post/*.png) em JPEG público (posts/) e põe-nos na fila
  python publisher.py send      -> envia a fila para o Instagram (só se PUBLISH_AUTO=1)

Duas maneiras de publicar (escolhe-se com PUBLISH_BACKEND):
  webhook : chama um webhook (Make, Zapier, n8n...) com {image_url, caption, id}; não precisa de app Meta própria
  graph   : API oficial do Instagram (precisa de IG_USER_ID e IG_ACCESS_TOKEN)

Segurança: sem PUBLISH_AUTO=1 não se envia nada; os posts ficam na fila (posts.json) e nos "Artifacts".
"""
import calendar
import json
import os
import shutil
import sys
import time

from PIL import Image

import layouts

POSTS_FILE = "posts.json"
POSTS_DIR = "posts"
CAROUSELS_FILE = "carousels.json"
STORIES_FILE = "stories.json"
SITE_URL = (os.environ.get("IMAGE_BASE_URL") or os.environ.get("SITE_URL") or "https://beyond100tennis.com").rstrip("/")
# IMAGE_BASE_URL (opcional): de onde o Instagram vai buscar as imagens, ex. https://beyond100.pages.dev (fora das regras de bots do domínio)
KEEP_DAYS = 30


def _load():
    try:
        with open(POSTS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(posts):
    with open(POSTS_FILE, "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)


def prepare(out_dir="out"):
    src = os.path.join(out_dir, "post")
    posts = _load()
    os.makedirs(POSTS_DIR, exist_ok=True)
    n = 0
    for day, entries in posts.items():
        for e in entries:
            if e.get("image"):
                continue
            png = os.path.join(src, e["file"])
            if not os.path.exists(png):
                continue                       # entrada de uma execução anterior que já foi tratada
            stem = os.path.splitext(e["file"])[0] + "-" + day
            Image.open(png).convert("RGB").save(os.path.join(POSTS_DIR, stem + ".jpg"), quality=92)
            cap = os.path.splitext(png)[0] + ".txt"
            if os.path.exists(cap):
                shutil.copy(cap, os.path.join(POSTS_DIR, stem + ".txt"))
            fj = os.path.splitext(png)[0] + ".facts.json"
            if os.path.exists(fj):
                shutil.copy(fj, os.path.join(POSTS_DIR, stem + ".facts.json"))
            tg = os.path.splitext(png)[0] + ".tag"
            if os.path.exists(tg):
                shutil.copy(tg, os.path.join(POSTS_DIR, stem + ".tag"))
            e["image"], e["sent"] = stem + ".jpg", False
            vs = {"C": stem + ".jpg"}                    # 10/11/2026: modelos alternativos do mesmo resultado (A e B)
            for k in e.get("alts") or []:
                vp = os.path.splitext(png)[0] + f".{k}.png"
                if os.path.exists(vp):
                    Image.open(vp).convert("RGB").save(os.path.join(POSTS_DIR, f"{stem}-{k.lower()}.jpg"), quality=92)
                    vs[k] = f"{stem}-{k.lower()}.jpg"
            for k in "BC":                                   # 24/12/2026: os três layouts do mesmo cartão
                vp = layouts.irmao(png, k)
                if os.path.exists(vp):
                    Image.open(vp).convert("RGB").save(os.path.join(POSTS_DIR, layouts.irmao(stem + ".jpg", k)), quality=92)
            if len(vs) > 1:
                e["variants"] = vs
            n += 1
    # limpa ficheiros com mais de KEEP_DAYS dias
    cutoff = time.time() - KEEP_DAYS * 86400
    for fn in os.listdir(POSTS_DIR):
        fp = os.path.join(POSTS_DIR, fn)
        if os.path.getmtime(fp) < cutoff:
            os.remove(fp)
    _save(posts)
    print(f"Fila: {n} posts novos preparados.")


def _caption(e):
    fp = os.path.join(POSTS_DIR, os.path.splitext(e["image"])[0] + ".txt")
    fj = os.path.join(POSTS_DIR, os.path.splitext(e["image"])[0] + ".facts.json")
    if not os.path.exists(fp) and os.path.exists(fj):          # legenda adiada: escrita só agora, no momento de publicar
        try:
            import captions
            txt = captions.caption_from_pending(fj)
            if txt:
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(txt)
        except Exception as ex:
            print("Legenda adiada falhou:", type(ex).__name__, ex)
    try:
        with open(fp, encoding="utf-8") as f:
            return f.read().strip()[:2200]
    except OSError:
        return ""


def _tag(e):
    """Perfis a marcar na foto (ficheiro .tag: 1.ª linha jogador(es), separados por espaço; 2.ª torneio) -> (jogadores, torneio)."""
    fp = os.path.join(POSTS_DIR, os.path.splitext(e["image"])[0] + ".tag")
    try:
        with open(fp, encoding="utf-8") as f:
            ls = (f.read().split("\n") + ["", ""])[:2]
        return ls[0].strip().lstrip("@"), ls[1].strip().lstrip("@")
    except OSError:
        return "", ""


def _user_tags(tag, fans=True):
    """JSON no formato da API do Instagram: jogador no centro da foto, torneio no topo."""
    pl, tn = tag if isinstance(tag, tuple) else (tag, "")
    out = []
    pls = [x.lstrip("@") for x in (pl or "").split() if x.strip("@")]
    pls = pls[:20]                                          # limite do Instagram
    xs = [0.5] if len(pls) == 1 else [0.25, 0.75] if len(pls) == 2 else [round(0.1 + 0.8 * i / (len(pls) - 1), 3) for i in range(len(pls))]
    for i, (u, x) in enumerate(zip(pls, xs)):               # 3+ (cartões com vários jogadores, 16/12): espalhados em duas linhas
        out.append({"username": u, "x": x, "y": 0.45 if len(pls) <= 2 else (0.4 if i % 2 == 0 else 0.6)})
    if tn:
        out.append({"username": tn.lstrip("@"), "x": 0.5, "y": 0.12})
    if fans:                                                # 24/12/2026 (Afonso): fanpages que nos repostam, junto do atleta
        try:
            import authorised
            fs = authorised.fanpages([t["username"] for t in out], "tennis")[:max(0, 20 - len(out))]
        except Exception:
            fs = []
        for i, u in enumerate(fs):
            out.append({"username": u, "x": round((i + 1) / (len(fs) + 1), 3), "y": 0.88})
    return json.dumps(out) if out else ""


def _image_ready(url, wait_s=150):
    """O Instagram vai buscar a imagem ao site: só envia quando o URL já devolve mesmo um JPEG (o deploy do Cloudflare Pages
    pode demorar uns segundos; antes disso o Instagram recebe uma página HTML e dá o erro 'image format not supported')."""
    import requests
    t0, last = time.time(), ""
    while True:
        try:
            r = requests.get(url, timeout=20, headers={"Cache-Control": "no-cache"})
            if r.status_code == 200 and r.content[:3] == b"\xff\xd8\xff" and len(r.content) < 8 * 1024 * 1024:
                return True
            last = f"{r.status_code} {r.headers.get('content-type', '')}"
        except Exception as ex:
            last = type(ex).__name__
        if time.time() - t0 > wait_s:
            print(f"Imagem ainda não disponível ({last}): {url}")
            return False
        time.sleep(10)


def _send_webhook(url, image_url, caption, pid, tag=("", "")):
    import requests
    body = {"image_url": image_url, "caption": caption, "id": pid, "tag_username": (tag[0].split() or [""])[0], "tag_tournament": tag[1], "user_tags": _user_tags(tag)}
    r = requests.post(url, json=body, timeout=90)
    r.raise_for_status()
    return r


def _graph_host():
    """graph.instagram.com = 'Instagram API com login do Instagram' (sem página de Facebook); graph.facebook.com = login pelo Facebook."""
    return (os.environ.get("GRAPH_HOST") or "graph.facebook.com").strip()


def _gcheck(r):
    """Como raise_for_status, mas mostra no log a resposta da Meta (sem o token), para se perceber o erro."""
    if r.status_code >= 400:
        print("Instagram API:", r.status_code, (r.text or "")[:400].replace("\n", " "))
    r.raise_for_status()


def _send_graph(image_url, caption, tag=("", "")):
    import requests
    ver = os.environ.get("GRAPH_VERSION", "v21.0")
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    base = f"https://{_graph_host()}/{ver}"
    data = {"image_url": image_url, "caption": caption, "access_token": tok}
    if _user_tags(tag):
        data["user_tags"] = _user_tags(tag)
    r = requests.post(f"{base}/{uid}/media", data=data, timeout=60)
    _gcheck(r)
    cid = r.json()["id"]
    for _ in range(6):                          # o Instagram precisa de uns segundos para processar a imagem
        st = requests.get(f"{base}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=30).json()
        if st.get("status_code") in (None, "FINISHED"):
            break
        time.sleep(5)
    r = requests.post(f"{base}/{uid}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=60)
    _gcheck(r)
    _first_comment(r.json().get("id"), caption, tok)


def _first_comment(media_id, caption, tok):
    """Comenta logo a seguir a pergunta da legenda (puxa respostas). Só com a API oficial; FIRST_COMMENT=0 desliga."""
    if os.environ.get("FIRST_COMMENT", "1").strip() in ("0", "no", "off", "false") or not media_id:
        return
    q = next((ln.strip() for ln in (caption or "").split("\n") if ln.strip().endswith("?") and not ln.strip().startswith("#")), "")
    if not q:
        return
    import requests
    try:
        r = requests.post(f"{_graph_base()}/{media_id}/comments", data={"message": q[:300], "access_token": tok}, timeout=30)
        print("Primeiro comentário:", "ok" if r.status_code < 400 else f"falhou ({r.status_code})")
    except Exception as e:
        print("Primeiro comentário: erro", type(e).__name__)


def _graph_base():
    return f"https://{_graph_host()}/{os.environ.get('GRAPH_VERSION', 'v21.0')}"


def _graph_wait(cid, tok):
    import requests
    for _ in range(12):                          # o Instagram processa a imagem/vídeo em segundos
        st = requests.get(f"{_graph_base()}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=30).json()
        if st.get("status_code") in (None, "FINISHED"):
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError("Instagram: " + str(st))
        time.sleep(5)


def _send_graph_carousel(urls, caption):
    """Carrossel pela API oficial: um contentor por imagem, um contentor CAROUSEL e a publicação."""
    import requests
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    kids = []
    for u in urls[:10]:
        r = requests.post(f"{_graph_base()}/{uid}/media", data={"image_url": u, "is_carousel_item": "true", "access_token": tok}, timeout=60)
        _gcheck(r)
        kids.append(r.json()["id"])
    for k in kids:
        _graph_wait(k, tok)
    r = requests.post(f"{_graph_base()}/{uid}/media", data={"media_type": "CAROUSEL", "children": ",".join(kids),
                                                           "caption": caption, "access_token": tok}, timeout=60)
    _gcheck(r)
    cid = r.json()["id"]
    _graph_wait(cid, tok)
    r = requests.post(f"{_graph_base()}/{uid}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=60)
    _gcheck(r)
    _first_comment(r.json().get("id"), caption, tok)


def _send_graph_story(url):
    import requests
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    r = requests.post(f"{_graph_base()}/{uid}/media", data={"image_url": url, "media_type": "STORIES", "access_token": tok}, timeout=60)
    _gcheck(r)
    cid = r.json()["id"]
    _graph_wait(cid, tok)
    _gcheck(requests.post(f"{_graph_base()}/{uid}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=60))


def _backend():
    """3/12/2026: com token da Meta (IG_ACCESS_TOKEN) publica pela API oficial; IG_BACKEND=make volta ao Make."""
    import ig_api
    return "graph" if ig_api.available("tennis") else os.environ.get("PUBLISH_BACKEND", "webhook")


def _carousel_tags(c):
    """16/12/2026 (Afonso: "Não temos tags"): marcações por slide. c["tags"] = [[nomes] por slide] (rising/weekly);
    o carrossel do dia usa o .tag de cada resultado."""
    out = []
    for i, img in enumerate(c.get("images") or []):
        names = (c.get("tags") or [])[i] if i < len(c.get("tags") or []) else None
        if names:
            hs = []
            try:
                import result_card as _rc
                for n in names:
                    h = (_rc.handle_of(n) or "").lstrip("@")
                    if h and h not in hs:
                        hs.append(h)
            except Exception:
                pass
            out.append(_user_tags((" ".join(hs), "")) or None)
        else:
            out.append(_user_tags(_tag({"image": img})) or None)
    return out if any(out) else None


def _send_carousels():
    """Carrosséis (ex.: resumo semanal): webhook próprio com image_urls e image_1..image_10."""
    try:
        with open(CAROUSELS_FILE, encoding="utf-8") as f:
            queue = json.load(f)
    except (OSError, ValueError):
        return
    today = time.strftime("%Y-%m-%d", time.gmtime())
    old = [c for c in queue if not c.get("sent") and c.get("kind") == "daily" and c["id"][4:14] < today]
    for c in old:                                # 8/12/2026: o carrossel do dia não sai noutro dia
        c["sent"], c["skipped"] = True, "stale"
    if old:
        with open(CAROUSELS_FILE, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=2)
    pending = [c for c in queue if not c.get("sent")]
    if not pending:
        return False
    url = os.environ.get("MAKE_WEBHOOK_CAROUSEL_URL")
    if _backend() != "graph" and not url:
        print(f"{len(pending)} carrosséis na fila, mas falta MAKE_WEBHOOK_CAROUSEL_URL: nada enviado.")
        return False
    import requests
    for c in pending:
        try:
            _feitos = [e for es in _load().values() for e in es] + queue
        except Exception:
            _feitos = queue
        lay, _ = layouts.proximo(POSTS_DIR, c["images"][0], layouts.usados(_feitos, lambda x: x.get("sent_at") or ""))
        imgs = [layouts.irmao(n, lay) for n in c["images"]] if lay else c["images"]
        if not all(os.path.exists(os.path.join(POSTS_DIR, n)) for n in imgs):
            lay, imgs = None, c["images"]
        urls = [f"{SITE_URL}/posts/{n}" for n in imgs]
        if not all(_image_ready(u_, 60) for u_ in urls):
            continue
        body = {"id": c["id"], "caption": c["caption"][:2200], "image_urls": urls}
        body.update({f"image_{i}": u for i, u in enumerate(urls, 1)})
        try:
            if _backend() == "graph":
                import ig_api, ig_status
                try:
                    mid = ig_api.publish_carousel("tennis", urls, c["caption"][:2200], _carousel_tags(c))
                    ig_status.record("tennis", c["id"], True, mid)
                    c["ig_id"] = mid                 # 8/12/2026: para ligar às estatísticas sem adivinhar pela hora
                except ig_api.IGError as er:
                    ig_status.record("tennis", c["id"], False, str(er))
                    raise
            else:
                requests.post(url, json=body, timeout=30).raise_for_status()
        except Exception as ex:
            print(f"Carrossel {c['id']}: falhou ({type(ex).__name__}), tenta de novo mais tarde.")
            continue
        c["sent"], c["sent_at"] = True, time.strftime("%Y-%m-%d %H:%M", time.gmtime())
        if lay:
            c["layout"] = lay
        with open(CAROUSELS_FILE, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=2)
        print(f"Carrossel {c['id']}: enviado.")
        return True                              # 11/11/2026: um de cada vez (conta como um post do dia)
    return False


def _send_stories(account="tennis", path=None):
    """Envia as stories da fila (ténis: stories.json; padel: padel/data/stories.json). Regras iguais nas duas contas."""
    path = path or STORIES_FILE
    try:
        with open(path, encoding="utf-8") as f:
            queue = json.load(f)
    except (OSError, ValueError):
        return
    today = time.strftime("%Y-%m-%d", time.gmtime())
    stale = [c for c in queue if not c.get("sent") and (c.get("created") or "")[:10] < today]
    for c in stale:                              # stories são do dia: as antigas nunca saem
        c["sent"], c["skipped"] = True, "stale"
    if stale:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=2)
    nowm = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    late = [c for c in queue if not c.get("sent") and c.get("expires") and c["expires"] <= nowm]
    for c in late:                               # ex.: "jogos a seguir hoje" depois de o 1.º jogo já ter começado
        c["sent"], c["skipped"] = True, "late"
        print(f"Story {c['id']}: já desatualizada, não sai.")
    if late:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=2)
    pending = [c for c in queue if not c.get("sent")]
    sent_today = sorted(c.get("sent_at") or "" for c in queue if c.get("sent") and not c.get("skipped") and (c.get("sent_at") or "")[:10] == today)
    max_day = int(os.environ.get("STORY_MAX_PER_DAY") or "5")      # 8/12/2026 (análise): 3 -> 5 por dia e 3 h -> 1 h entre stories;
    gap_h = float(os.environ.get("STORY_GAP_H") or "1")           # com 3 h as do fim do dia ficavam fora de prazo (28 de 28 perdidas)
    if pending and len(sent_today) >= max_day:
        print(f"Stories: já saíram {len(sent_today)} hoje (máx. {max_day}), as restantes esperam.")
        return
    if pending and sent_today and time.time() - calendar.timegm(time.strptime(sent_today[-1], "%Y-%m-%d %H:%M")) < gap_h * 3600:
        print(f"Stories: a última saiu às {sent_today[-1][11:]} UTC, espera {gap_h:g} h entre stories.")
        return
    url = os.environ.get("MAKE_WEBHOOK_STORY_URL")
    if not pending:
        return
    import ig_api
    graph = ig_api.available(account) if account != "tennis" else _backend() == "graph"
    if account != "tennis" and not graph:
        print("Stories de padel só saem pela API da Meta (sem token): nada enviado.")
        return
    if not graph and not url:
        print(f"{len(pending)} stories na fila, mas falta MAKE_WEBHOOK_STORY_URL: nada enviado.")
        return
    import requests
    for c in pending[:1]:                       # uma de cada vez (intervalo entre stories)
        if not _image_ready(f"{SITE_URL}/posts/{c['image']}", 60):
            continue
        try:
            if graph:
                try:
                    ig_api.publish_story(account, image_url=f"{SITE_URL}/posts/{c['image']}", user_tags=c.get("tags") or None)
                except ig_api.IGError as ex:
                    if not c.get("tags") or "fetch" in str(ex).lower():   # imagem ainda não acessível à Meta: tenta na próxima
                        raise
                    print(f"Story {c['id']}: marcações recusadas ({ex}), sai sem elas.")
                    ig_api.publish_story(account, image_url=f"{SITE_URL}/posts/{c['image']}")
            else:
                requests.post(url, json={"id": c["id"], "image_url": f"{SITE_URL}/posts/{c['image']}"}, timeout=30).raise_for_status()
        except Exception as ex:
            print(f"Story {c['id']}: falhou ({type(ex).__name__}), tenta de novo mais tarde.")
            continue
        c["sent"], c["sent_at"] = True, time.strftime("%Y-%m-%d %H:%M", time.gmtime())
        with open(path, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=2)
        print(f"Story {c['id']}: enviado.")


def _daily_carousel(posts, now_l, now_score=12.0):
    """8/12/2026 (análise do Instagram: carrossel semanal com alcance mediano 116, resultado solto 15): ao fim do dia
    (DAILY_CAROUSEL_HOUR, Lisboa) junta num carrossel os resultados do dia que não saíram sozinhos (até 8 cartões,
    os de maior interesse; mínimo DAILY_CAROUSEL_MIN). Finais e excecionais (12+) continuam a sair sozinhos.
    Entra na fila carousels.json e sai na hora de publicação seguinte, contando como 1 post. Desligar: DAILY_CAROUSEL=0."""
    day = now_l.strftime("%Y-%m-%d")
    cid = f"day-{day}"
    try:
        with open(CAROUSELS_FILE, encoding="utf-8") as f:
            queue = json.load(f)
    except (OSError, ValueError):
        queue = []
    if any(c.get("id") == cid for c in queue):
        return None
    since = time.time() - 24 * 3600
    pick = []
    for d, es in posts.items():
        for e in es:
            if not str(e.get("id")).isdigit() or not e.get("image"):
                continue
            if e.get("sent") and e.get("skipped") not in ("stale",):
                continue                         # já saiu sozinho (ou foi recusado pelo Instagram)
            if (e.get("created") or 0) < since or "final" in (e.get("reasons") or []) or float(e.get("score") or 0) >= now_score:
                continue
            if not os.path.exists(os.path.join(POSTS_DIR, e["image"])):
                continue
            pick.append(e)
    pick.sort(key=lambda e: -float(e.get("score") or 0))
    pick = pick[:int(os.environ.get("DAILY_CAROUSEL_MAX") or "8")]
    if len(pick) < int(os.environ.get("DAILY_CAROUSEL_MIN") or "3"):
        print(f"Carrossel do dia: só {len(pick)} resultados, não sai.")
        return None
    try:
        from result_card import load_results
        by = {str(r.get("id")): r for r in load_results()}
    except Exception:
        by = {}
    lines = []
    for e in pick:
        r = by.get(str(e.get("id")))
        if r and r.get("winner") in (1, 2):
            w, l = r["p%d" % r["winner"]]["name"], r["p%d" % (3 - r["winner"])]["name"]
            t = (r.get("tournament") or "").split(",")[0].strip()
            lines.append(f"• {w} def. {l}" + (f" ({t})" if t else ""))
    cap = ("Beyond the top 100 today 🎾\n\n" + "\n".join(lines) +
           "\n\nSwipe for every result. Full draws and scores: link in bio 🔗\nFollow @beyond100.tennis for the stories beyond the top 100."
           "\n\n#tennis #ATPChallenger #WTA #ITFTennis #beyond100")
    queue.append({"id": cid, "kind": "daily", "images": [e["image"] for e in pick], "caption": cap[:2200], "sent": False,
                  "created": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "results": [str(e.get("id")) for e in pick]})
    for e in pick:
        e["sent"], e["skipped"] = True, "in-carousel"
    _save(posts)
    with open(CAROUSELS_FILE, "w", encoding="utf-8") as f:
        json.dump(queue[-30:], f, ensure_ascii=False, indent=2)
    print(f"Carrossel do dia {cid}: {len(pick)} resultados na fila.")
    return cid


def send():
    posts = _load()
    pending = [(d, e) for d, es in posts.items() for e in es if e.get("image") and not e.get("sent")]
    if os.environ.get("PUBLISH_AUTO") != "1":
        print(f"{len(pending)} posts na fila, mas PUBLISH_AUTO não está a 1: nada enviado.")
        return
    _send_stories()
    backend = _backend()
    limit = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 36 * 3600))
    from datetime import datetime
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Lisbon")
    env = lambda k, d: (os.environ.get(k) or "").strip() or d
    s_from, s_to = int(env("SEND_FROM", "8")), int(env("SEND_TO", "23"))
    gap_min, weak_from = int(env("SEND_GAP_MIN", "45")), int(env("SEND_WEAK_FROM", "20"))
    morning_until, morning_max = int(env("SEND_MORNING_UNTIL", "16")), int(env("SEND_MORNING_MAX", "2"))
    strong, exc = float(env("SEND_STRONG_SCORE", "8")), float(env("EXCEPTION_SCORE", "9"))
    morning_min = float(env("SEND_MORNING_MIN", "9"))
    max_day, extra = int(env("MAX_POSTS_PER_DAY", "3")), int(env("EXTRA_POSTS", "2"))
    now_l = datetime.fromisoformat(os.environ["SEND_TEST_NOW"]).replace(tzinfo=tz) if os.environ.get("SEND_TEST_NOW") else datetime.now(tz)
    in_window = s_from <= now_l.hour < s_to
    is_res = lambda e: str(e.get("id")).isdigit()
    is_prev = lambda e: str(e.get("id")).startswith("preview-")
    men_first = env("MEN_FIRST", "1") != "0"
    _gcache = {}

    def gender(e):                              # cartões antigos sem "gender": procura no arquivo de resultados
        if e.get("gender"):
            return e["gender"]
        if not _gcache:
            try:
                from result_card import load_results
                _gcache.update({r.get("id"): r.get("gender") for r in load_results()})
            except Exception:
                _gcache[None] = None
        return _gcache.get(e.get("id"))

    def prio(x):                                # MEN_FIRST=1: resultados masculinos primeiro; dentro de cada grupo, o maior interesse
        return ((1 if men_first and gender(x[1]) == "women" else 0), -(x[1].get("score") or 0))

    def sent_dt(e):
        try:
            return datetime.strptime(e["sent_at"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("UTC")).astimezone(tz)
        except (KeyError, ValueError):
            return None
    archived = set()                            # 9/11/2026: posts que o Afonso arquivou no Instagram não contam para o máximo do dia
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archived_posts.txt"), encoding="utf-8") as f:
            archived = {ln.split("#")[0].strip() for ln in f if ln.split("#")[0].strip()}
    except OSError:
        pass
    try:                                        # 10/11/2026: o botão "Arquivei" do admin grava aqui (repositório de dados)
        with open("archived_posts.json", encoding="utf-8") as f:
            archived |= {str(x) for x in json.load(f) if x}
    except (OSError, ValueError, TypeError):
        pass
    sent = [(e, sent_dt(e)) for es in posts.values() for e in es if e.get("sent") and not e.get("skipped") and str(e.get("id")) not in archived]
    sent = [(e, t) for e, t in sent if t]
    res_today = sum(1 for e, t in sent if is_res(e) and t.date() == now_l.date())
    last = max([t for e, t in sent if not is_prev(e)], default=None)
    # 11/11/2026 (Afonso: o carrossel e o Power Ranking saíram ao mesmo tempo): os carrosséis contam como post do dia,
    # respeitam o intervalo e as horas de publicação, e quando sai um nada mais sai nesta execução.
    # 22/12/2026 (Afonso): no máximo 1 publicação por dia no feed do ténis (Reels à parte; +1 só para um resultado 12+).
    day_top = min(int(env("DAY_MAX_POSTS", "3")), int(env("TENNIS_DAY_MAX", "1")))
    if env("DAILY_CAROUSEL", "1") == "1" and day_top > 1 and now_l.hour >= int(env("DAILY_CAROUSEL_HOUR", "20")):
        try:
            _daily_carousel(posts, now_l, float(env("SEND_NOW_SCORE", "12")))
        except Exception as ex:                 # nunca parar a publicação por causa do carrossel
            print(f"Carrossel do dia: falhou ({type(ex).__name__}: {ex}).")
    try:
        with open(CAROUSELS_FILE, encoding="utf-8") as f:
            _cq = json.load(f)
    except (OSError, ValueError):
        _cq = []
    _ct = [sent_dt(c) for c in [c for c in _cq if not c.get("skipped")] if c.get("sent")]
    _ct = [t for t in _ct if t]
    last = max([t for t in [last] + _ct if t], default=None)
    gap_ok = last is None or (now_l - last).total_seconds() >= gap_min * 60
    _slots = sorted(int(x) for x in env("POST_SLOTS", "10,13,18").split(",") if x.strip().isdigit())
    _day_now = sum(1 for e, t in sent if t.date() == now_l.date()) + sum(1 for t in _ct if t.date() == now_l.date())
    _open = sum(1 for h in _slots if now_l.hour >= h)
    if any(not c.get("sent") for c in _cq):
        if in_window and gap_ok and _day_now < min(_open, day_top):
            if _send_carousels():
                print("Carrossel publicado: o resto da fila espera pela próxima hora de publicação.")
                return
        else:
            print(f"Carrossel na fila: espera pela próxima hora de publicação ({_day_now} publicados hoje, intervalo {'ok' if gap_ok else 'curto'}).")
    if not pending:
        print("Fila vazia.")
        return

    # 10/11/2026: modelos a rodar. Um resultado com variantes sai no modelo que não apareceu nos 2 últimos posts.
    recent_styles = [x.get("style") or "C" for x, _ in sorted(((x, t) for x, t in sent if is_res(x)), key=lambda p: p[1])][-2:]

    def pick(e):
        vs = e.get("variants") or {}
        for k in ("C", "A", "B"):
            if k in vs and k not in recent_styles:
                return k, vs[k]
        return "C", e["image"]

    def _sem_tag(e):
        """12/12/2026 (Afonso: todos os posts com os jogadores tagados): um resultado sem perfil do vencedor espera (TAGS_OBRIGATORIAS=0 desliga).
        Regista os nomes em tags_em_falta_tenis.json para serem procurados no Instagram."""
        if not is_res(e) or _tag(e)[0] or env("TAGS_OBRIGATORIAS", "1").lower() in ("0", "no", "off", "false"):
            return False
        nomes = []
        try:
            with open(os.path.join(POSTS_DIR, os.path.splitext(e["image"])[0] + ".facts.json"), encoding="utf-8") as f:
                fa = json.load(f).get("facts") or {}
            nomes = [str((fa.get(k) or {}).get("name")) for k in ("p1", "p2") if (fa.get(k) or {}).get("name")]
            _wn = (fa.get("p%s" % fa.get("winner")) or {}).get("name")
            try:                                      # 13/12/2026: conta encontrada entretanto (autorizados / handles_novos.json) -> escreve o .tag e o post sai
                import authorised
                _h = _wn and authorised.handle(_wn, "tennis")
            except Exception:
                _h = None
            if _h:
                _tf = os.path.join(POSTS_DIR, os.path.splitext(e["image"])[0] + ".tag")
                _old = (open(_tf, encoding="utf-8").read().split("\n") + ["", ""])[:2] if os.path.exists(_tf) else ["", ""]
                with open(_tf, "w", encoding="utf-8") as f:
                    f.write(_h + "\n" + _old[1].strip())
                print(f"Post {e.get('id')}: conta de {_wn} encontrada ({_h}), já não espera.")
                return False
        except (OSError, ValueError):
            pass
        fp = "tags_em_falta_tenis.json"
        try:
            with open(fp, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d[str(e.get("id"))] = {"jogadores": nomes, "desde": d.get(str(e.get("id")), {}).get("desde") or time.strftime("%Y-%m-%d", time.gmtime())}
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"Post {e.get('id')}: espera, falta o perfil do vencedor (tags_em_falta_tenis.json).")
        return True

    def send_one(d, e):
        if _sem_tag(e):
            return False
        lay, img = layouts.proximo(POSTS_DIR, e["image"], layouts.usados([x for x, _ in sent] + _cq, lambda x: x.get("sent_at") or ""))
        style = None
        if not lay and e.get("variants"):
            style, img = pick(e)
        url = f"{SITE_URL}/posts/{img}"
        if not _image_ready(url):               # fica na fila e tenta na próxima execução
            return False
        try:
            if backend == "graph":                 # 3/12/2026: API oficial (a resposta da Meta é a confirmação)
                import ig_api, ig_status
                try:
                    tags = _user_tags(_tag(e)) or None
                    try:
                        import authorised as _au
                        _col = _au.collaborators(json.loads(tags) if isinstance(tags, str) else tags, "tennis")
                    except Exception:
                        _col = []
                    try:
                        mid = ig_api.publish_image("tennis", url, _caption(e), tags, collaborators=_col)
                        if ig_api.LAST_COLLAB:
                            e["collab"] = ig_api.LAST_COLLAB
                    except ig_api.IGError as er0:          # identificação recusada (perfil privado/errado): sai sem ela
                        if not tags:
                            raise
                        so = _user_tags(_tag(e), fans=False) or None
                        mid = None
                        if so and so != tags:              # 24/12/2026: a recusa pode ser da fanpage -> tenta só com os atletas
                            try:
                                mid = ig_api.publish_image("tennis", url, _caption(e), so, collaborators=_col)
                                if ig_api.LAST_COLLAB:
                                    e["collab"] = ig_api.LAST_COLLAB
                            except ig_api.IGError as er0b:
                                er0 = er0b
                        if not mid:
                            print(f"Post {e.get('id')}: identificação recusada ({str(er0)[:80]}), publica sem ela.")
                            mid = ig_api.publish_image("tennis", url, _caption(e), None)
                    ig_status.record("tennis", e.get("id"), True, mid)
                    e["ig_id"] = mid                 # 8/12/2026: para ligar às estatísticas sem adivinhar pela hora
                except ig_api.IGError as er:
                    msg = str(er)
                    ig_status.record("tennis", e.get("id"), False, msg)
                    e["ig_tries"] = int(e.get("ig_tries") or 0) + 1
                    e["ig_error"] = msg
                    if e["ig_tries"] >= 3:
                        e["sent"], e["skipped"] = True, "instagram: " + msg[:80]
                    _save(posts)
                    print(f"Post {e.get('id')}: o Instagram recusou ({msg[:120]}), tentativa {e['ig_tries']}/3.")
                    return False
            else:
                import ig_status
                ok, msg = ig_status.parse(_send_webhook(os.environ["MAKE_WEBHOOK_URL"], url, _caption(e), e.get("id"), _tag(e)))
                ig_status.record("tennis", e.get("id"), ok, msg)
                if ok is False:                 # 25/11/2026: a Make diz que o Instagram recusou: tenta outra vez (máx. 3), depois desiste
                    e["ig_tries"] = int(e.get("ig_tries") or 0) + 1
                    e["ig_error"] = msg
                    if e["ig_tries"] >= 3:
                        e["sent"], e["skipped"] = True, "instagram: " + msg[:80]
                    _save(posts)
                    print(f"Post {e.get('id')}: o Instagram recusou ({msg[:120]}), tentativa {e['ig_tries']}/3.")
                    return False
        except Exception as ex:                 # falhou: fica na fila para a próxima execução
            print(f"Post {e.get('id')}: falhou ({type(ex).__name__}), tenta de novo mais tarde.")
            return False
        e["sent"] = True
        e["sent_at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
        if lay:
            e["layout"], e["sent_image"] = lay, img
        if style:
            e["style"], e["sent_image"] = style, img
            print(f"Post {e.get('id')}: modelo {style} (últimos: {', '.join(recent_styles) or '-'}).")
        print(f"Post {e.get('id')}: enviado ({backend}).")
        _save(posts)
        return True

    # 9/11/2026 (pedido do Afonso): no máximo DAY_MAX_POSTS (3) por dia no feed, contando tudo (resultados, antevisões,
    # especiais e carrosséis), e que sejam os melhores do dia. Em vez de publicar à medida que os jogos acabam, há 3 horas de
    # publicação (POST_SLOTS, Lisboa: 10h, 13h, 18h desde 10/12/2026; antes 13h, 18h, 21h); em cada uma sai o post com mais interesse na fila das últimas 24 h.
    # Um post excecional (SEND_NOW_SCORE, 12+: título, surpresa gigante) não espera pela hora, mas conta para os 3.
    day_max = day_top
    slots = sorted(int(x) for x in env("POST_SLOTS", "10,13,18").split(",") if x.strip().isdigit())
    now_score = float(env("SEND_NOW_SCORE", "12"))
    prev_score = float(env("PREVIEW_SCORE", "9"))
    other_score = float(env("SPECIAL_SCORE", "9"))
    for d, e in pending:                                          # antiguidade: resultados com mais de 24 h e antevisões com mais de 12 h não saem
        age = time.time() - (e.get("created") or 0) if e.get("created") else None
        old = d < limit or (age is not None and age > (12 if is_prev(e) else float(env("RESULT_MAX_AGE_H", "16"))) * 3600)   # 9/11/2026: 24 h -> 16 h
        if old:
            e["sent"], e["skipped"] = True, "stale"
    _save(posts)
    pending = [(d, e) for d, e in pending if not e.get("sent")]
    if not pending:
        print("Fila vazia.")
        return
    # 16/11/2026 (Afonso: a Andreescu saiu 3 vezes em 4 posts): quem foi protagonista de um post nas últimas 48 h (vencedor de um
    # resultado ou jogador de uma antevisão) não volta a sair, exceto quando ganha o título (final). O lugar passa para o seguinte.
    try:
        from result_card import load_results
        _by = {str(r.get("id")): r for r in load_results()}
    except Exception as ex:
        print("Repetição: sem resultados para comparar:", type(ex).__name__)
        _by = {}
    try:                                                          # antevisões: o jogo ainda não está nos resultados
        with open("upcoming.json", encoding="utf-8") as f:
            for u in json.load(f).get("matches", []):
                _by.setdefault(str(u.get("id")), u)
    except (OSError, ValueError):
        pass

    def _who(e):
        i = str(e.get("id"))
        r = _by.get(i.replace("preview-", ""))
        if not r:
            return set()
        if i.startswith("preview-") or r.get("winner") not in (1, 2):
            return {r["p1"]["name"], r["p2"]["name"]}
        return {r["p%d" % r["winner"]]["name"]} if i.isdigit() else set()
    rep_h = float(env("REPEAT_H", "48"))
    _shown = set()
    for x, t in sent:
        if (now_l - t).total_seconds() < rep_h * 3600:
            _shown |= _who(x)
    _keep = []
    for d, e in pending:
        is_title = is_res(e) and "final" in (e.get("reasons") or [])
        if _shown & _who(e) and not is_title and (is_res(e) or is_prev(e)):
            print(f"Post {e.get('id')}: fica de fora ({', '.join(sorted(_shown & _who(e)))} já saiu nas últimas {rep_h:.0f} h).")
            continue
        _keep.append((d, e))
    pending = _keep
    # 14/12/2026 (Afonso): nos torneios que autorizaram os vídeos, o vídeo tem prioridade sobre a foto. O post com foto de um
    # jogo desses espera TV_WAIT_H horas (desde que o cartão foi feito) para dar tempo ao torneio de publicar o vídeo;
    # se o vídeo chegar, reels.tournament_video faz o Reel e tira a foto da fila; se não, a foto sai depois da espera.
    try:
        from reels import tournament_video as _tv
        _tvw = float(env("TV_WAIT_H", "3")) * 3600
        try:                                      # jogos que já têm Reel com o vídeo do torneio: a foto nunca sai (o Reel tem prioridade)
            _tvr = {str(i.get("result")) for i in json.load(open("reels.json", encoding="utf-8")).get("items", []) if i.get("kind") == "tvideo"}
        except (OSError, ValueError, AttributeError):
            _tvr = set()
        _keep = []
        for d, e in pending:
            if str(e.get("id")) in _tvr:
                e["sent"], e["skipped"] = True, "vídeo do torneio"
                print(f"Post {e.get('id')}: não sai, já há o Reel com o vídeo do torneio deste jogo.")
                continue
            _r = _by.get(str(e.get("id"))) if is_res(e) else None
            _age = time.time() - (e.get("created") or 0) if e.get("created") else None
            if _r and _age is not None and _age < _tvw and _tv.tournament_of(_r.get("tournament"), "tennis"):
                print(f"Post {e.get('id')}: espera pelo vídeo do torneio ({_age / 3600:.1f} h de {_tvw / 3600:g} h).")
                continue
            _keep.append((d, e))
        pending = _keep
        if _tvr:
            _save(posts)
    except Exception as ex:
        print("Vídeo do torneio (espera): erro", type(ex).__name__, ex)
    if not pending:
        print("Fila vazia (depois da regra de repetição).")
        return
    try:
        with open(CAROUSELS_FILE, encoding="utf-8") as f:
            _car = json.load(f)
    except (OSError, ValueError):
        _car = []
    car_today = 0
    for c in _car:
        try:
            if c.get("sent") and datetime.strptime(c["sent_at"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("UTC")).astimezone(tz).date() == now_l.date():
                car_today += 1
        except (KeyError, ValueError, TypeError):
            pass
    sent_today = [e for e, t in sent if t.date() == now_l.date()]
    try:                                        # 16/11/2026: os Reels contam para o máximo do dia
        from reels.make import sent_today as _reels_today
        # 8/12/2026 (análise: Reels com ~13x o alcance de um post solto): deixam de contar, salvo REELS_IN_CAP=1
        reels_today = _reels_today("tennis") if env("REELS_IN_CAP", "0") == "1" else 0
    except Exception:
        reels_today = 0
    day_count = len(sent_today) + car_today + reels_today
    # 9/11/2026: um 4.º post só para algo excecional (12+), no máximo 1 por dia e só se nenhum dos de hoje já era 12+
    exc_done = any(float(e.get("score") or 0) >= now_score for e in sent_today if is_res(e))
    best_pend = max((float(e.get("score") or 0) for _, e in pending if is_res(e)), default=0)
    cap = day_max + (1 if (best_pend >= now_score and not exc_done) else 0)
    if day_count >= cap:
        print(f"Já saíram {day_count} posts hoje (máximo {day_max}, +1 só para 12+): {len(pending)} esperam ou caducam.")
        return

    title_tag_bonus = float(env("TITLE_TAG_BONUS", "2"))

    def value(e):
        if is_prev(e):
            return prev_score
        if not is_res(e):
            return float(e.get("score") or other_score)
        v = float(e.get("score") or 0)
        # 25/11/2026 (Instagram: a campeã identificada que partilhou teve 3.982 visualizações, os resultados soltos ~20):
        # títulos de quem tem Instagram identificado passam à frente
        if "final" in (e.get("reasons") or []) and any("taggable" in str(r) for r in (e.get("reasons") or [])):
            v += title_tag_bonus
        return v
    # antevisões são antes do jogo: saem logo (dentro da janela), mas contam para o máximo do dia
    for d, e in [x for x in pending if is_prev(x[1])]:
        if in_window and day_count < day_max:
            print(f"Antevisão {e.get('id')}: sai já (antes do jogo), {day_count + 1}/{day_max} hoje.")
            if send_one(d, e):
                return
    pending = [x for x in pending if not is_prev(x[1])]
    if not pending:
        return
    # 25/11/2026: no máximo RESULT_PLAIN_MAX (1) resultado "solto" por dia (sem ser final nem excecional 12+);
    # finais, antevisões e listas continuam com as regras de sempre
    plain = lambda e: is_res(e) and "final" not in (e.get("reasons") or []) and float(e.get("score") or 0) < now_score
    plain_today = sum(1 for x in sent_today if plain(x))
    # 22/12/2026 (Afonso): com 1 post por dia, um resultado solto só sai na última hora (18h), se não houver nada melhor
    _early = now_l.hour < slots[-1] if slots else False
    if _early or plain_today >= int(env("RESULT_PLAIN_MAX", "1")):
        _n = len(pending)
        pending = [x for x in pending if not plain(x[1])]
        if len(pending) < _n:
            print(f"{_n - len(pending)} resultados soltos esperam ({'só às ' + str(slots[-1]) + 'h' if _early else 'já saiu ' + str(plain_today) + ' hoje'}).")
        if not pending:
            return
    order = sorted(pending, key=lambda x: (-value(x[1]), prio(x)[0], x[1].get("created") or 0))
    d, e = order[0]
    v = value(e)
    slots_open = sum(1 for h in slots if now_l.hour >= h)
    if v >= now_score and gap_ok and in_window:
        print(f"Post {e.get('id')} é excecional ({v:g}): sai já ({day_count + 1}/{cap} hoje).")
        send_one(d, e)
        return
    if not in_window:
        print(f"Fora da janela de publicação ({s_from}h-{s_to}h Lisboa): {len(pending)} posts esperam.")
        return
    if day_count >= day_max:
        print(f"Já saíram {day_count} posts hoje (máximo {day_max}); só um 12+ pode ainda sair.")
        return
    # 9/11/2026: fasquia por hora (SLOT_MIN, alinhada com POST_SLOTS): 13h só 10+, 18h só 9+, 21h o melhor que houver.
    # Se a hora cedo não tiver nada à altura, o lugar fica guardado para mais tarde (sai depois, com a fasquia dessa hora).
    mins = [float(x) for x in env("SLOT_MIN", "10,9,0").split(",") if x.strip()]
    cur = max((k for k, h in enumerate(slots) if now_l.hour >= h), default=None)
    bar = mins[cur] if cur is not None and cur < len(mins) else 0
    # 10/11/2026 (Afonso: "não queremos dias em branco, só se for péssimo"): se à 2.ª hora (18h) ainda não saiu nenhum post
    # hoje, a fasquia desce para SLOT_RESCUE_MIN (8). Abaixo de 8 é "péssimo" e continua a não sair.
    rescue = float(env("SLOT_RESCUE_MIN", "8"))
    if cur is not None and cur >= 1 and day_count == 0 and bar > rescue:
        print(f"Ainda nenhum post hoje: às {slots[cur]}h a fasquia desce de {bar:g} para {rescue:g}.")
        bar = rescue
    # 10/12/2026 (Afonso): com poucos jogos (ex.: dezembro) a fasquia desce para SLOT_RESCUE_MIN, para os lugares não ficarem vazios
    if cur is not None and len(pending) <= int(env("LOW_VOLUME_N", "4")) and bar > rescue:
        print(f"Poucos posts na fila ({len(pending)}): às {slots[cur]}h a fasquia desce de {bar:g} para {rescue:g}.")
        bar = rescue
    if slots_open and day_count < slots_open and v < bar:
        print(f"Hora de publicação ({slots[cur]}h), mas o melhor da fila ({e.get('id')}, {v:g}) não chega a {bar:g}: o lugar fica para mais tarde.")
        return
    if day_count >= slots_open:
        nxt = next((h for h in slots if h > now_l.hour), None)
        print(f"{day_count} publicados hoje; próxima hora de publicação: {f'{nxt}h' if nxt else 'amanhã'}. "
              f"Melhor na fila: {e.get('id')} ({v:g}).")
        return
    if not gap_ok:
        print(f"Último post há menos de {gap_min} min: espera pela próxima execução.")
        return
    print(f"Hora de publicação: sai o melhor da fila, {e.get('id')} ({v:g}), {day_count + 1}/{day_max} hoje.")
    send_one(d, e)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "prepare":
        prepare(sys.argv[2] if len(sys.argv) > 2 else "out")
    elif cmd == "send":
        send()
    else:
        sys.exit("Uso: python publisher.py prepare|send")
