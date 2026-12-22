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
    spec = _load(os.path.join("especiais", f"{kind}-{year}.json"), {}).get(sport)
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


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        run(dt.datetime(2026, 12, 24, 18, 30, tzinfo=ZoneInfo("Europe/Lisbon")))
    else:
        run()
