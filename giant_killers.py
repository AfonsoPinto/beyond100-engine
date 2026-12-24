"""Giant Killers: o post semanal de ténis com um dado curioso (24/12/2026, estilo aprovado pelo Afonso).

Sextas a partir das 18h (Lisboa), desde 8/1/2027. As maiores diferenças de ranking vencidas nos últimos 14 dias.
Só entra quem NUNCA esteve tão alto como o adversário (history.json): assim um regresso de lesão não passa por surpresa;
sem histórico do vencedor, não entra. Só com foto; com menos de 3 nomes não sai nada.

  python giant_killers.py post out            na sexta, a partir das 18h, põe o cartão na fila
  python giant_killers.py card out.png        só desenha (para conferir)"""
import datetime as dt
import json
import os
import sys
import time

from PIL import ImageDraw

import modern_cards as mc
import season_review as sr

START = dt.date(2027, 1, 8)
DAYS = 14


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def career_best(h):
    """Melhor ranking de sempre no histórico (None se não houver)."""
    v = [h.get("br")] + [x[1] for x in h.get("rk") or [] if len(x) > 1]
    v = [x for x in v if isinstance(x, int) and x > 0]
    return min(v) if v else None


def rows(today, has_photo, n=4):
    import webapp
    hist = _load("history.json", {}).get("p") or {}
    res = _load("results.json", [])
    since = (today - dt.timedelta(days=DAYS)).isoformat()
    best_seen = {}                                   # o melhor ranking visto nos nossos jogos (cobre o que o histórico ainda não tem)
    for r in res:
        for p in (r.get("p1") or {}, r.get("p2") or {}):
            if isinstance(p.get("rank"), int) and p["rank"] > 0:
                best_seen[p["name"]] = min(p["rank"], best_seen.get(p["name"], p["rank"]))
    out = []
    for r in res:
        if r.get("winner") not in (1, 2) or not since <= (r.get("date") or "")[:10] <= today.isoformat():
            continue
        w = r["winner"] - 1
        W, L = r["p%d" % (w + 1)], r["p%d" % (2 - w)]
        a, b, g = W.get("rank"), L.get("rank"), r.get("games") or [[], []]
        if " / " in W["name"] or not (isinstance(a, int) and isinstance(b, int) and a > b > 0):
            continue
        if len(g[0]) < 2 or max(g[0][-1], g[1][-1]) < 6:          # sem desistências
            continue
        cb = career_best(hist.get(webapp.slugify(W["name"])) or {})
        if cb is None or min(cb, best_seen.get(W["name"], cb)) <= b:
            continue
        score = " ".join(f"{x}-{y}" for x, y in zip(g[w], g[1 - w]))
        out.append({"gap": a - b, "a": a, "b": b, "w": W["name"], "l": L["name"], "score": score,
                    "t": (r.get("tournament") or "").split(",")[0]})
    top, seen = [], set()
    for x in sorted(out, key=lambda x: -x["gap"]):
        if x["w"] not in seen and has_photo(x["w"]):
            seen.add(x["w"])
            top.append(x)
        if len(top) == n:
            break
    return top


def _has_photo(name):
    try:
        import features
        return bool(features._hero_photo(name)[0])
    except Exception:
        return False


def card(out, top):
    img = sr._canvas(str(dt.date.today().year))
    d = ImageDraw.Draw(img)
    x = sr._pill(d, 64, 64, "BEYOND100", sr.CREAM, sr.BG)
    sr._pill(d, x + 12, 64, "THE NUMBER", sr.ACC, sr.BG)
    mc._paste_sq(img, "GIANT", "black", 170, sr.CREAM, 60, 140, 950, sx=0.74)
    mc._paste_sq(img, "KILLERS", "black", 170, sr.ACC, 60, 286, 950, sx=0.74)
    d = ImageDraw.Draw(img)
    d.text((66, 456), "Biggest ranking gaps overturned in the last two weeks", font=mc.F("semi", 30), fill=sr.SOFT)
    y, credits = 506, []
    for i, r in enumerate(top):
        sr._glass(img, [64, y, sr.W - 64, y + 154], a=30, r=40, fill=(sr.ACC + (255,)) if i == 0 else None)
        av, cr = sr._rounded_photo(r["w"], (134, 134), radius=30)
        img.alpha_composite(av, (74, y + 10))
        credits.append(cr)
        d = ImageDraw.Draw(img)
        fg, sf = (sr.BG, sr.BG) if i == 0 else (sr.CREAM, sr.SOFT)
        d.text((240, y + 40), r["w"], font=mc._fit(d, r["w"], "xb", 36, 520), fill=fg, anchor="lm")
        t = f"No. {r['a']} beat No. {r['b']} {r['l']}"
        d.text((240, y + 84), t, font=mc._fit(d, t, "semi", 25, 560, 16), fill=sf, anchor="lm")
        t = f"{r['score']} · {r['t']}"
        d.text((240, y + 120), t, font=mc._fit(d, t, "semi", 22, 560, 14), fill=sf, anchor="lm")
        d.text((sr.W - 90, y + 64), str(r["gap"]), font=mc.F("black", 72), fill=fg, anchor="rm")
        d.text((sr.W - 90, y + 116), "PLACES", font=mc.F("xb", 18), fill=sf, anchor="rm")
        y += 164
    sr._foot(img, credits, "Data: Beyond100 match results · ATP / WTA rankings")
    img.convert("RGB").save(out, quality=93)
    return out


def caption(top):
    lines = ["Giant killers ⚡ The biggest ranking gaps overturned in the last two weeks."]
    lines += [f"{r['w']} (No. {r['a']}) beat {r['l']} (No. {r['b']}) {r['score']} in {r['t']}." for r in top]
    lines.append("#tennis #beyond100 #atp #wta")
    import captions
    return captions._finish("\n".join(lines), "news")


def post(out_dir="out"):
    from zoneinfo import ZoneInfo
    import result_card as rc
    now = dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    today = now.date()
    if today < START or today.weekday() != 4 or now.hour < 18:
        return None
    pid = f"news-giants-{today.isoformat()}"
    posts = _load(rc.POSTS_FILE, {})
    if any(e.get("id") == pid for v in posts.values() for e in v):
        return None
    top = rows(today, _has_photo)
    if len(top) < 3:
        print("Giant killers: menos de 3 nomes com foto, não sai.")
        return None
    pdir = os.path.join(out_dir, "post")
    os.makedirs(pdir, exist_ok=True)
    png = os.path.join(pdir, pid + ".png")
    sr.SHOWN.clear()
    card(png, top)
    open(os.path.splitext(png)[0] + ".txt", "w", encoding="utf-8").write(caption(top))
    try:
        import captions
        print("Giant killers: marcados", captions.tag_players(png, sr.SHOWN))
    except Exception as e:
        print("Giant killers: marcações falharam:", type(e).__name__, e)
    posts.setdefault(time.strftime("%Y-%m-%d", time.gmtime()), []).append({"id": pid, "score": 0, "reasons": ["season"], "file": pid + ".png"})
    json.dump(posts, open(rc.POSTS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Giant killers: na fila.")
    return png


if __name__ == "__main__":
    if sys.argv[1] == "post":
        post(sys.argv[2] if len(sys.argv) > 2 else "out")
    else:
        card(sys.argv[2], rows(dt.date.today(), _has_photo))
