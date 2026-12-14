"""Stories automáticos (1080x1920): campeão da final e resultados do dia. Prioridade a imagens.

  python stories.py out          -> gera os stories em falta (hora UTC >= STORY_HOUR; 1 resumo por dia + 1 por final)
  python stories.py out --force  -> gera já (teste)

Usa só results.json (dados públicos) e fotos com licença livre/tuas em photos/. Fila: stories.json.
O publisher.py envia-os (máx. STORY_MAX_PER_DAY por dia, com STORY_GAP_H horas de intervalo).
"""
import json
import os
import sys
import time

from PIL import Image, ImageDraw, ImageOps

import photo_cards as pc
import webapp
from fetch_photos import slug

RESULTS_FILE, STORIES_FILE, PHOTO_DIR = "results.json", "stories.json", os.environ.get("PHOTO_DIR", "photos")
STORY_HOUR = int(os.environ.get("STORY_HOUR") or "20")       # hora UTC a partir da qual sai o resumo do dia
MIN_RESULTS = int(os.environ.get("STORY_MIN_RESULTS", "3"))
OOP_HOUR = int(os.environ.get("ORDER_STORY_HOUR") or "9")    # hora UTC da story "Today's matches to watch" (0 = desligada)
MAX_FINALS = 2
W, H = 1080, 1920
GREEN, CREAM, VOLT, SOFT, DEEP, EDGE = pc.GREEN, pc.CREAM, pc.VOLT, pc.SOFT, pc.DEEP, pc.EDGE
SERIF_B, SERIF_I, SANS_B = pc.SERIF_B, pc.SERIF_I, pc.SANS_B


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def photo_of(name):
    fp, cr = _photo_of(name)
    if fp is None and os.environ.get("FETCH_PHOTOS") == "1":          # só licença livre; falhas ficam em cache
        try:
            from fetch_photos import fetch_photo
            fetch_photo(name, None, PHOTO_DIR)
            fp, cr = _photo_of(name)
        except Exception as e:
            print("Foto:", type(e).__name__)
    return fp, cr


def _photo_of(name):
    cr = _load(os.path.join(PHOTO_DIR, "credits.json"), {})
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        fp = os.path.join(PHOTO_DIR, slug(name) + ext)
        if os.path.exists(fp):
            return fp, cr.get(slug(name) + ext)
    return None, None


def _bg():
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    top, bot = (17, 66, 51), (8, 34, 26)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return im


def _logo(img, y=130):
    d = ImageDraw.Draw(img)
    f = pc.font(SERIF_B, 36)
    t = "BEYOND100"
    tw = sum(d.textlength(c, font=f) for c in t) + 10 * (len(t) - 1)
    d.rounded_rectangle([W / 2 - tw / 2 - 34, y - 38, W / 2 + tw / 2 + 34, y + 38], radius=38, fill=CREAM)
    pc.spaced(d, W / 2, y, t, f, GREEN, 10)


def _score(r):
    w = r["winner"]
    a, b = (r["games"][0], r["games"][1]) if w == 1 else (r["games"][1], r["games"][0])
    return "  ".join(f"{x}-{y}" for x, y in zip(a, b))


def _day_matches(results, day):
    out = []
    for r in results:
        if r.get("date") != day or webapp.classify(r)[1] != "singles" or not webapp.match_stats(r) or (r.get("src") == "espn" and os.environ.get("POSTS_USE_ESPN", "1") != "1"):
            continue
        g, lv, tag = webapp.classify(r)[0], webapp.classify(r)[2], webapp.classify(r)[3]
        score = {"tour": 3, "challenger": 2, "itf": 0.5, "other": 0}[lv] + {0: 3, 1: 2, 2: 1}.get(webapp._round_rank(r.get("round")), 0)
        w = r["p%d" % r["winner"]]["name"]
        score += 1.5 if photo_of(w)[0] else 0                    # prioridade a jogos com imagem
        out.append((score, r))
    out.sort(key=lambda x: -x[0])
    return [r for _, r in out]


def _clean(cr):
    return (cr or "").replace("Photo: ", "").replace("Foto: ", "").strip()


def _who(p):
    """Jogador para os desenhos novos (stories_design): nome, ranking, perfil (só confirmado), foto livre e crédito."""
    import result_card
    fp, cr = photo_of(p["name"])
    try:
        h = result_card.handle_of(p["name"], p.get("bd"))
    except Exception:
        h = None
    return {"name": p["name"], "rank": p.get("rank") or p.get("ranking"), "handle": h, "photo": fp, "credit": _clean(cr)}


def _sets(r):
    w = r["winner"]
    a, b = (r["games"][0], r["games"][1]) if w == 1 else (r["games"][1], r["games"][0])
    return list(zip(a, b))


def _label(r):
    tag = webapp.classify(r)[3]
    t = webapp.base_tournament(r.get("tournament", ""))
    return " · ".join(x for x in [f"{tag} · {t}" if tag and tag not in t else t, r.get("round") or ""] if x)


def _day_label(day):
    return time.strftime("%b %d", time.strptime(day, "%Y-%m-%d")).replace(" 0", " ").upper()


def story_champion(r, title=None, rnd=None):
    """Devolve (imagem, tags)."""
    import stories_design as sd
    sd.use("tennis")
    w = r["winner"]
    win, los = r["p%d" % w], r["p%d" % (3 - w)]
    c = _who(win)
    c.update(opp=los["name"], opp_rank=los.get("rank"), sets=_sets(r), level=webapp.classify(r)[3],
             tournament=webapp.base_tournament(r.get("tournament", "")), date=_day_label(r["date"]), title=title, round=rnd)
    img, tags = sd.champion(c)
    h = (_who(los).get("handle") or "").lstrip("@")                    # 11/12/2026: o adversário também
    if h and h not in {t["username"] for t in tags}:
        tags.append({"username": h, "x": 0.5, "y": 0.8})
    return img, tags


def story_results(day, rows):
    """Devolve (imagem, tags). rows: os jogos do dia já ordenados (o 1.º é o destaque)."""
    import stories_design as sd
    sd.use("tennis")
    out = []
    for r in rows[:4]:
        w = r["winner"]
        x = _who(r["p%d" % w])
        los = r["p%d" % (3 - w)]
        x.update(opp=los["name"], opp_rank=los.get("rank"), sets=_sets(r), label=_label(r))
        x["opp_handle"] = _who(los).get("handle")
        out.append(x)
    img, tags = sd.results(_day_label(day), out)
    # 11/12/2026 (Afonso: "há stories que não tagam os jogadores todos"): também os adversários com perfil confirmado
    for i, x in enumerate(out):
        h = (x.get("opp_handle") or "").lstrip("@")
        if h and h not in {t["username"] for t in tags}:
            tags.append({"username": h, "x": 0.35 if i == 0 else 0.6, "y": round(0.51 if i == 0 else (1130 + 110 + 160 * (i - 1)) / 1920, 3)})
    return img, tags


def _watch_list(day):
    """Os jogos de hoje (ordem de jogo) com mais interesse e ainda por começar."""
    ranks = {v.get("name"): v.get("rank") for v in _load("ranks.json", {}).values()}
    now = time.strftime("%Y-%m-%dT%H:%M", time.gmtime())
    out = []
    for x in _load("fixtures.json", {}).get("matches", []):
        if (x.get("day") or (x.get("t") or "")[:10]) != day or (x.get("t") or "") < now or x.get("tour") not in ("atp", "wta", "challenger"):
            continue
        a, b = x["p1"]["name"], x["p2"]["name"]
        if not a or not b or "." in a.split()[0] or "." in b.split()[0]:      # nome abreviado: não sabemos quem é ao certo
            continue
        ra, rb = x["p1"].get("rank") or ranks.get(a), x["p2"].get("rank") or ranks.get(b)
        sc = {"atp": 3, "wta": 3, "challenger": 2}[x["tour"]] + {0: 4, 1: 3, 2: 2}.get(webapp._round_rank(x.get("round")), 0)
        if isinstance(ra, int) and isinstance(rb, int):
            sc += 1.5 if min(ra, rb) <= 100 < max(ra, rb) else 0            # top 100 contra alguém de fora: o nosso ângulo
        if not (photo_of(a)[0] and photo_of(b)[0]):     # 14/12/2026 (Afonso): nada sai sem foto do jogador
            continue
        out.append((sc, x, ra, rb))
    out.sort(key=lambda z: (-z[0], z[1].get("t") or ""))
    return out[:3]


def story_watch(day, rows):
    """Devolve (imagem, tags). rows = [(pontos, jogo, rank1, rank2)] de _watch_list (máx. 3, por hora)."""
    import stories_design as sd
    sd.use("tennis")
    ms = []
    for _, x, ra, rb in sorted(rows, key=lambda z: z[1].get("t") or "")[:3]:
        a, b = _who(x["p1"]), _who(x["p2"])
        a["rank"], b["rank"] = ra, rb
        t = x.get("t") or ""
        ms.append({"time": t[11:16] if len(t) >= 16 else None, "label": " · ".join(v for v in [x.get("tp"), x.get("round")] if v), "a": a, "b": b})
    return sd.watch(_day_label(day), ms)


def run_morning(out_dir="out", force=False):
    """Story da manhã com os jogos a seguir hoje (a partir de ORDER_STORY_HOUR UTC; 1 por dia, com 3+ jogos)."""
    now = time.gmtime()
    day = time.strftime("%Y-%m-%d", now)
    if not OOP_HOUR or (not force and not (OOP_HOUR <= now.tm_hour < OOP_HOUR + 4)):
        return []
    queue = _load(STORIES_FILE, [])
    sid = f"watch-{day}"
    if not force and any(s["id"] == sid for s in queue):
        return []
    rows = _watch_list(day)
    if len(rows) < 3:
        print(f"Story da manhã: só {len(rows)} jogos com interesse na ordem de jogo, não sai.")
        return []
    os.makedirs("posts", exist_ok=True)
    os.makedirs(os.path.join(out_dir, "stories"), exist_ok=True)
    img, tags = story_watch(day, rows)
    name = f"story-{sid}.jpg"
    img.save(os.path.join("posts", name), quality=92)
    img.save(os.path.join(out_dir, "stories", f"story-{sid}.png"))
    first = min((x.get("t") or "") for _, x, _a, _b in rows)
    ent = {"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", now), "tags": tags}
    if len(first) >= 16:
        ent["expires"] = first[:16].replace("T", " ")                  # depois do 1.º jogo da lista já não faz sentido
    queue = [s for s in queue if s["id"] != sid] + [ent]
    with open(STORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(queue[-40:], f, ensure_ascii=False, indent=2)
    print("Story da manhã: na fila.")
    return [name]


def run(out_dir="out", force=False):
    now = time.gmtime()
    day = time.strftime("%Y-%m-%d", now)
    if not force and now.tm_hour < STORY_HOUR:
        print("Stories: ainda não é a hora do resumo.")
        return []
    queue = _load(STORIES_FILE, [])
    have = {s["id"] for s in queue}
    results = _load(RESULTS_FILE, [])
    os.makedirs("posts", exist_ok=True)
    os.makedirs(os.path.join(out_dir, "stories"), exist_ok=True)
    made = []

    def add(sid, made_):
        img, tags = made_
        name = f"story-{sid}.jpg"
        img.save(os.path.join("posts", name), quality=92)
        img.save(os.path.join(out_dir, "stories", f"story-{sid}.png"))
        queue.append({"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", now), "tags": tags})
        made.append(name)

    _hasph = lambda r: bool(photo_of(r["p%d" % r["winner"]]["name"])[0])    # 14/12/2026 (Afonso): nada sai sem foto do jogador
    finals = [r for r in _day_matches(results, day) if (r.get("round") or "").strip().lower() in ("final", "finals") and _hasph(r)]
    for r in finals[:MAX_FINALS]:
        sid = f"champion-{r.get('id')}"
        if force or sid not in have:
            queue = [s for s in queue if s["id"] != sid]
            add(sid, story_champion(r))
    # 10/12/2026 (Afonso aprovou): story extra para a maior surpresa do dia (vencedor com ranking muito pior), no máx. 1 por dia
    def _gap(r):
        w, l = r["p%d" % r["winner"]], r["p%d" % (3 - r["winner"])]
        rw, rl = w.get("rank") or w.get("ranking"), l.get("rank") or l.get("ranking")
        if not (isinstance(rw, int) and isinstance(rl, int)) or rl > 150:
            return 0
        return rw - rl if (rw >= 3 * rl and rw - rl >= 100) else 0
    ups = sorted((r for r in _day_matches(results, day) if r not in finals and r.get("winner") in (1, 2) and _gap(r) and _hasph(r)), key=_gap, reverse=True)
    if ups and (force or f"upset-{ups[0].get('id')}" not in have):
        r = ups[0]
        sid = f"upset-{r.get('id')}"
        queue = [s for s in queue if s["id"] != sid]
        img, tags = story_champion(r, title="UPSET", rnd=r.get("round") or "")
        add(sid, (img, tags))
    rows = [r for r in _day_matches(results, day) if r.get("winner") in (1, 2) and _hasph(r)]     # só vencedores com foto
    sid = f"results-{day}"
    if len(rows) >= MIN_RESULTS and (force or sid not in have):
        queue = [s for s in queue if s["id"] != sid]
        add(sid, story_results(day, rows))
    with open(STORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(queue[-40:], f, ensure_ascii=False, indent=2)
    print(f"Stories: {len(made)} novos na fila.")
    return made


if __name__ == "__main__":
    if "--morning" in sys.argv:
        run_morning(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "out", "--force" in sys.argv)
        sys.exit(0)
    try:
        run_morning(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "out")
    except Exception as e:
        print("Story da manhã: erro", e)
    run(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "out", "--force" in sys.argv)
