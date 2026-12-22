"""Stories sazonais automáticas (22/12/2026, Afonso: "tentemos ter automático estas coisas sazonais, storie e website").
Todos os anos, nas duas contas, sem ninguém mexer:
  - 24/12 a partir das 18h (Lisboa): story "MERRY XMAS" com as fotos (reais) de até 4 jogadores;
  - 31/12 a partir das 18h: story "<ano>" com as fotos dos jogadores dentro dos números ("The <ano> Wishlist is up").
Jogadores: os do especial desse ano, se existir especiais/<tipo>-<ano>.json ({"tennis": [{"name","handle","photo"}], "padel": [...]})
— escrito quando se monta o post especial — senão os autorizados com foto (autorizadas/registo.json).
Nada sai sem foto real; cada story marca os jogadores que mostra. Uma story por conta e por ocasião (id xmas-AAAA / ny-AAAA)."""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageOps

from especiais import natal as M
from especiais import ano_novo as N

W, H = 1080, 1920
f, VOLT, CREAM = M.f, M.VOLT, M.CREAM


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def people(kind, year, sport):
    spec = None if kind == "x" else _load(os.path.join("especiais", f"{kind}-{year}.json"), {}).get(sport)
    if spec:
        return [p for p in spec if p.get("photo") and os.path.exists(p["photo"])]
    lista = [e for e in _load("autorizadas/lista.json", []) if e.get("sport") == sport]
    reg = _load("autorizadas/registo.json", [])
    base = "padel/photos/autorizadas" if sport == "padel" else "photos/autorizadas"
    out = []
    for e in lista:
        rs = sorted([r for r in reg if r.get("player") == e["name"] and (r.get("sport") or "tennis") == sport], key=lambda r: r.get("saved") or "")
        if rs and os.path.exists(os.path.join(base, rs[-1]["file"])):
            out.append({"name": e["name"], "handle": e["handle"], "photo": os.path.join(base, rs[-1]["file"])})
    return out


def faces(im, ps, y0, R=150, per=2):
    d = ImageDraw.Draw(im); tags = []; n = len(ps)
    for i, p in enumerate(ps):
        row, col = divmod(i, per); k = min(per, n - row * per)
        x = W * (col + 1) / (k + 1); y = y0 + row * (2 * R + 50)
        a = ImageOps.fit(Image.open(p["photo"]).convert("RGB"), (2 * R, 2 * R), centering=(.55, .4))
        m = Image.new("L", (2 * R, 2 * R), 0); ImageDraw.Draw(m).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
        d.ellipse([x - R - 8, y - R - 8, x + R + 8, y + R + 8], fill=VOLT); im.paste(a, (int(x - R), int(y - R)), m)
        tags.append({"username": p["handle"].lstrip("@"), "x": round(x / W, 3), "y": round(y / H, 3)})
    return tags


def xmas(sport, ps):
    P = M.PAL[sport]; M.W, M.H = W, H
    try:
        im = M.bg(sport, 77); s, c = M.layer(); M.snow(c, 160, 3); M.lights(c, 250, 230, 70, 9, 1); im.alpha_composite(M.to_pil(s))
    finally:
        M.W, M.H = 1080, 1350
    tags = faces(im, ps[:4], 860)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 380), P["brand"], font=f("Inter-ExtraBold.otf", 32), fill=VOLT, anchor="mm")
    d.text((W // 2, 520), "MERRY XMAS", font=f("InterDisplay-Black.otf", 150), fill=CREAM, anchor="mm")
    d.text((W // 2, 1440), "Our Christmas special is up.", font=f("Inter-SemiBold.otf", 44), fill=CREAM, anchor="mm")
    d.rounded_rectangle([W // 2 - 230, 1500, W // 2 + 230, 1580], radius=40, fill=VOLT)
    d.text((W // 2, 1540), "SEE THE NEW POST", font=f("Inter-ExtraBold.otf", 30), fill=P["bg"], anchor="mm")
    return im.convert("RGB"), tags


def newyear(sport, ps, year):
    P = M.PAL[sport]; im = Image.new("RGB", (W, H), P["bg"])
    photos = [p["photo"] for p in ps]
    photos = (photos * 9)[:9]
    col = N.collage(photos, W, 1100, 3); m = Image.new("L", (W, 1100), 0); md = ImageDraw.Draw(m); bs = 620
    while md.textlength(str(year)[:2], font=f("InterDisplay-Black.otf", bs)) > W - 140: bs -= 10
    md.text((W // 2, 40), str(year)[:2], font=f("InterDisplay-Black.otf", bs), fill=255, anchor="mt"); b = m.getbbox()
    md.text((W // 2, b[3] + 10), str(year)[2:], font=f("InterDisplay-Black.otf", bs), fill=255, anchor="mt")
    im.paste(col, (0, 280), m)
    from PIL import ImageFilter
    edge = m.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
    im.paste(Image.new("RGB", (W, 1100), VOLT), (0, 280), edge)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 260), P["brand"] + " · HAPPY NEW YEAR", font=f("Inter-ExtraBold.otf", 30), fill=VOLT, anchor="mm")
    d.text((W // 2, 1440), f"The {year} Wishlist is up.", font=f("InterDisplay-Black.otf", 64), fill=CREAM, anchor="mm")
    d.rounded_rectangle([W // 2 - 230, 1510, W // 2 + 230, 1590], radius=40, fill=VOLT)
    d.text((W // 2, 1550), "SEE THE NEW POST", font=f("Inter-ExtraBold.otf", 30), fill=P["bg"], anchor="mm")
    tags = [{"username": p["handle"].lstrip("@"), "x": round(.15 + .7 * i / max(1, len(ps) - 1), 3), "y": .45} for i, p in enumerate(ps[:20])]
    return im, tags


def run(now=None):
    now = now or dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    if now.hour < 18 or (now.month, now.day) not in ((12, 24), (12, 31)):
        return
    kind, year = ("xmas", now.year) if now.day == 24 else ("ny", now.year + 1)
    for sport in ("tennis", "padel"):
        sid = f"{kind}-{year}"
        if sport == "tennis":
            qf, name, outdir = "stories.json", f"story-{sid}.jpg", "posts"
        else:
            from padel import posts as pp
            qf, name, outdir = os.path.join("padel", "data", "stories.json"), f"padel-story-{sid}.jpg", pp.POSTS_DIR
        q = _load(qf, [])
        if any(x["id"] == sid for x in q):
            continue
        ps = people(kind, year, sport)
        if not ps:
            print(f"Sazonal {sport} {sid}: sem jogadores com foto real, não sai.")
            continue
        img, tags = xmas(sport, ps) if kind == "xmas" else newyear(sport, ps, year)
        os.makedirs(outdir, exist_ok=True); img.save(os.path.join(outdir, name), quality=92)
        q.append({"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "tags": tags})
        json.dump(q[-40:], open(qf, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"Sazonal {sport}: story {sid} na fila ({len(tags)} marcados).")




# ── Outras épocas (22/12/2026): Grand Slams, início/fim de época, Dia da Mulher, Namorados, Páscoa, Halloween ──
import math, random
import cairocffi as cairo
import seasonal_calendar as SC

THEME = {"slam": ((233, 205, 140), "trophy"), "season": (VOLT, "ball"), "wrap": (VOLT, "ball"), "finals": ((233, 205, 140), "trophy"),
         "women": ((196, 150, 255), "spark"), "valentine": ((255, 110, 130), "heart"), "easter": ((246, 214, 140), "egg"), "halloween": ((255, 140, 40), "bat")}


def _motif(c, kind, col, seed):
    r = random.Random(seed); rgb = M.rgb
    for _ in range(14):
        x, y, s = r.uniform(60, W - 60), r.choice([r.uniform(250, 700), r.uniform(1600, 1820)]), r.uniform(18, 40)
        c.save(); c.translate(x, y); c.rotate(r.uniform(-.4, .4)); c.set_source_rgba(*rgb(col, r.uniform(.35, .8)))
        if kind == "heart":
            c.move_to(0, s * .35); c.curve_to(-s, -s * .3, -s * .4, -s, 0, -s * .35); c.curve_to(s * .4, -s, s, -s * .3, 0, s * .35); c.fill()
        elif kind == "egg":
            c.scale(.78, 1); c.arc(0, 0, s * .6, 0, 2 * math.pi); c.fill()
        elif kind == "bat":
            c.move_to(-s, 0); c.curve_to(-s * .6, -s * .5, -s * .3, -s * .1, 0, -s * .3); c.curve_to(s * .3, -s * .1, s * .6, -s * .5, s, 0)
            c.curve_to(s * .6, -s * .1, s * .3, s * .2, 0, 0); c.curve_to(-s * .3, s * .2, -s * .6, -s * .1, -s, 0); c.fill()
        elif kind == "trophy":
            c.rectangle(-s * .35, -s * .5, s * .7, s * .55); c.fill(); c.rectangle(-s * .1, 0, s * .2, s * .35); c.fill(); c.rectangle(-s * .3, s * .35, s * .6, s * .12); c.fill()
        elif kind == "spark":
            c.move_to(0, -s * .6)
            for k, (dx, dy) in enumerate([(s * .15, -s * .15), (s * .6, 0), (s * .15, s * .15), (0, s * .6), (-s * .15, s * .15), (-s * .6, 0), (-s * .15, -s * .15)]): c.line_to(dx, dy)
            c.close_path(); c.fill()
        else:
            c.arc(0, 0, s * .45, 0, 2 * math.pi); c.fill()
        c.restore()


def event_story(sport, e, ps):
    eid, title, sub, theme = e[0], e[6], e[7], e[8]
    P = M.PAL[sport]; col, motif = THEME.get(theme, (VOLT, "ball")); M.W, M.H = W, H
    try:
        im = M.bg(sport, hash(eid) % 97); s, c = M.layer(); _motif(c, motif, col, hash(eid) % 991); im.alpha_composite(M.to_pil(s))
    finally:
        M.W, M.H = 1080, 1350
    tags = faces(im, ps[:4], 900)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 300), P["brand"], font=f("Inter-ExtraBold.otf", 32), fill=col, anchor="mm")
    sz = 160
    while d.textlength(title, font=f("InterDisplay-Black.otf", sz)) > W - 120: sz -= 6
    d.text((W // 2, 470), title, font=f("InterDisplay-Black.otf", sz), fill=CREAM, anchor="mm")
    lines, cur = [], ""
    for w in sub.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f("Inter-SemiBold.otf", 42)) > W - 180: lines.append(cur); cur = w
        else: cur = t
    lines.append(cur)
    for i, ln in enumerate(lines[:2]): d.text((W // 2, 600 + i * 56), ln, font=f("Inter-SemiBold.otf", 42), fill=col, anchor="mm")
    d.text((W // 2, 1560), P["follow"], font=f("Inter-SemiBold.otf", 30), fill=CREAM, anchor="mm")
    return im.convert("RGB"), tags


def _ranked_tennis(tour=None, lo=101, hi=250, n=12):
    """Jogadores do ranking 101–250 com foto licenciada no site (photos/<slug>.jpg) e conta conhecida."""
    import re, unicodedata
    slug = lambda t: re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).strip("-")
    er = _load("espn_rank.json", {}); hd = {k.lower(): v for k, v in _load("handles.json", {}).items() if isinstance(v, str)}
    out = []
    for t in ([tour] if tour else ["atp", "wta"]):
        for x in er.get(t, []):
            fp = os.path.join("photos", slug(x["n"]) + ".jpg"); h = hd.get(x["n"].lower())
            if lo <= x["r"] <= hi and h and os.path.exists(fp):
                out.append({"name": x["n"], "handle": h, "photo": fp, "r": x["r"]})
    out.sort(key=lambda p: p["r"])
    return out[:n]


def event_people(e, sport):
    ps = people("x", 0, sport)                                       # autorizados com foto (1.º: são os que mais repartilham)
    if sport == "tennis":
        seen = {p["name"] for p in ps}
        ps += [p for p in _ranked_tennis("wta" if e[8] == "women" else None) if p["name"] not in seen]
    if e[8] == "women":
        if sport == "tennis":
            women = {x["n"] for x in _load("espn_rank.json", {}).get("wta", [])}
        else:
            pl = _load(os.path.join("padel", "data", "players.json"), [])
            women = {x.get("name") for x in (pl if isinstance(pl, list) else pl.values()) if x.get("category") == "women"}
        ps = [p for p in ps if p["name"] in women]
    au = [p for p in ps if "r" not in p]; rest = [p for p in ps if "r" in p]
    random.Random(e[0]).shuffle(au); random.Random(e[0] + "r").shuffle(rest)
    def _portrait(p):                                                # foto principal (a toda a página): de preferência ao alto,
        try:                                                         # onde o jogador ocupa mais espaço
            with Image.open(p["photo"]) as im:
                return im.height / im.width
        except Exception:
            return 0
    out = (au[:2] + rest)[:4] if rest else au[:4]
    pool = au + rest; tall = [p for p in pool if _portrait(p) >= 1.1]   # a foto principal roda entre as fotos ao alto,
    if tall:                                                             # para cada época ter um jogador diferente
        import zlib
        h = tall[zlib.crc32(e[0].encode()) % len(tall)]
        out = [h] + [p for p in out if p is not h][:3]
    return out


def run_events(now=None):
    now = now or dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    if now.hour < 18:
        return
    for sport in ("tennis", "padel"):
        e = SC.current(now.date(), sport)
        if not e or e[1] != now.date():
            continue
        sid = e[0]
        if sport == "tennis":
            qf, name, outdir = "stories.json", f"story-{sid}.jpg", "posts"
        else:
            from padel import posts as pp
            qf, name, outdir = os.path.join("padel", "data", "stories.json"), f"padel-story-{sid}.jpg", pp.POSTS_DIR
        q = _load(qf, [])
        if any(x["id"] == sid for x in q):
            continue
        ps = event_people(e, sport)
        if len(ps) < 2:
            print(f"Época {sid} ({sport}): menos de 2 jogadores com foto real, não sai.")
            continue
        from especiais import epocas as EP
        img, tags = EP.DRAW.get(e[8], event_story)(sport, e, ps)
        if img is None:
            print(f"Época {sid} ({sport}): sem dados para o desenho, não sai."); continue
        os.makedirs(outdir, exist_ok=True); img.save(os.path.join(outdir, name), quality=92)
        q.append({"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "tags": tags})
        json.dump(q[-40:], open(qf, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"Época {sport}: story {sid} na fila ({len(tags)} marcados).")


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        run(dt.datetime(2026, 12, 24, 18, 30, tzinfo=ZoneInfo("Europe/Lisbon")))
    else:
        run()
        run_events()
