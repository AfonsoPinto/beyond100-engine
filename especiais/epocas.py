"""Stories das épocas, cada uma com desenho próprio (22/12/2026, Afonso: "não sei o que cada imagem tem de alusivo à época").
Tudo desenhado por código (cairo), sem IA; fotos reais dos jogadores em círculos, marcados na story. 1080x1920."""
import math, random
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageOps

from especiais import natal as M

W, H = 1080, 1920
f, rgb, CREAM, VOLT = M.f, M.rgb, M.CREAM, M.VOLT
WHITE, INK = (255, 255, 255), (12, 12, 14)


def layer():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); return s, cairo.Context(s)


def grad(c, top, bot):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgba(0, *rgb(top)); g.add_color_stop_rgba(1, *rgb(bot)); c.set_source(g); c.paint()


def ball(c, x, y, r, col=VOLT, seam=WHITE, kind="tennis"):
    g = cairo.RadialGradient(x - r * .38, y - r * .4, r * .08, x, y, r * 1.02)
    hi = tuple(min(255, int(v * 1.12 + 30)) for v in col); lo = tuple(int(v * .62) for v in col)
    g.add_color_stop_rgba(0, *rgb(hi)); g.add_color_stop_rgba(.55, *rgb(col)); g.add_color_stop_rgba(1, *rgb(lo))
    c.set_source(g); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
    c.save(); c.arc(x, y, r, 0, 2 * math.pi); c.clip(); c.set_source_rgba(*rgb(seam, .95)); c.set_line_width(max(2.5, r * .075))
    if kind == "tennis":
        c.arc(x - r * 1.28, y, r * .88, -.95, .95); c.stroke(); c.arc(x + r * 1.28, y, r * .88, math.pi - .95, math.pi + .95); c.stroke()
    else:
        c.arc(x - r * .2, y + r * 1.55, r * 1.2, math.pi + .8, 2 * math.pi - .55); c.stroke()
    c.restore()


def faces(im, ps, pts, R, ring):
    d = ImageDraw.Draw(im); tags = []
    for p, (x, y) in zip(ps, pts):
        a = ImageOps.fit(Image.open(p["photo"]).convert("RGB"), (2 * R, 2 * R), centering=(.55, .4))
        m = Image.new("L", (2 * R, 2 * R), 0); ImageDraw.Draw(m).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
        d.ellipse([x - R - 8, y - R - 8, x + R + 8, y + R + 8], fill=ring); im.paste(a, (int(x - R), int(y - R)), m)
        tags.append({"username": p["handle"].lstrip("@"), "x": round(x / W, 3), "y": round(y / H, 3)})
    return tags


def text_c(d, y, t, font, fill, maxw=W - 120):
    sz = font.size
    while d.textlength(t, font=font) > maxw and sz > 30:
        sz -= 6; font = f(font.path.split("/")[-1], sz)
    d.text((W // 2, y), t, font=font, fill=fill, anchor="mm")


def finish(im, P, top, title, sub, col_t, col_s, foot):
    d = ImageDraw.Draw(im)
    d.text((W // 2, 280), top, font=f("Inter-ExtraBold.otf", 32), fill=col_s, anchor="mm")
    text_c(d, 400, title, f("InterDisplay-Black.otf", 150), col_t)
    text_c(d, 515, sub, f("Inter-SemiBold.otf", 42), col_s)
    d.text((W // 2, 1600), foot, font=f("Inter-SemiBold.otf", 30), fill=col_t, anchor="mm")


# ── Grand Slams: o court do torneio visto de cima, na cor da superfície ──
SLAM = {"ao": ((24, 92, 180), (16, 60, 130), (255, 255, 255), "HARD COURT · MELBOURNE"),
        "rg": ((196, 96, 52), (150, 66, 36), (255, 255, 255), "CLAY · PARIS"),
        "wim": ((62, 128, 58), (40, 96, 40), (255, 255, 255), "GRASS · LONDON"),
        "uso": ((44, 96, 160), (52, 120, 70), (255, 255, 255), "HARD COURT · NEW YORK")}


def slam(sport, e, ps):
    key = e[0].split("-")[1]; inner, outer, line, where = SLAM[key]
    s, c = layer(); grad(c, outer, tuple(int(v * .7) for v in outer))
    if key == "wim":
        for k in range(0, H, 120):
            c.set_source_rgba(1, 1, 1, .05 if (k // 120) % 2 else 0); c.rectangle(0, k, W, 120); c.fill()
    cx, top, bot, half = W / 2, 700, 1820, 330
    c.set_source_rgba(*rgb(inner)); c.rectangle(cx - half - 40, top - 40, 2 * half + 80, bot - top + 80); c.fill()
    c.set_source_rgba(*rgb(line, .95)); c.set_line_width(7)
    c.rectangle(cx - half, top, 2 * half, bot - top); c.stroke()
    sg = half * .75
    for x in (cx - sg, cx + sg): c.move_to(x, top); c.line_to(x, bot); c.stroke()
    mid = (top + bot) / 2; c.set_line_width(10); c.move_to(cx - half - 30, mid); c.line_to(cx + half + 30, mid); c.stroke(); c.set_line_width(7)
    for y in (mid - 300, mid + 300): c.move_to(cx - sg, y); c.line_to(cx + sg, y); c.stroke()
    c.move_to(cx, mid - 300); c.line_to(cx, mid + 300); c.stroke()
    if key == "rg":
        r = random.Random(5)
        for _ in range(900): c.set_source_rgba(1, .85, .7, r.uniform(.03, .1)); c.arc(r.uniform(0, W), r.uniform(top, bot), r.uniform(1, 3), 0, 2 * math.pi); c.fill()
    ball(c, cx + 160, mid - 420, 26)
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s))
    tags = faces(im, ps[:4], [(cx - sg / 2 - 20, mid - 160), (cx + sg / 2 + 20, mid - 160), (cx - sg / 2 - 20, mid + 160), (cx + sg / 2 + 20, mid + 160)], 105, WHITE)
    finish(im, M.PAL[sport], where, e[6], "SLAM WEEK · THE PLAYERS BEYOND THE TOP 100", WHITE, WHITE, M.PAL[sport]["follow"])
    return im.convert("RGB"), tags


# ── Início da época: folha de calendário "DAY 1" ──
def season(sport, e, ps):
    P = M.PAL[sport]; s, c = layer(); grad(c, P["mid"], P["bg"])
    x0, y0, w, h = 190, 640, 700, 720
    c.set_source_rgba(0, 0, 0, .3); c.rectangle(x0 + 14, y0 + 20, w, h); c.fill()
    c.set_source_rgba(*rgb(CREAM)); c.rectangle(x0, y0, w, h); c.fill()
    c.set_source_rgba(*rgb(VOLT)); c.rectangle(x0, y0, w, 170); c.fill()
    for k in range(6):
        c.set_source_rgba(*rgb(P["bg"])); c.arc(x0 + 80 + k * 108, y0 + 12, 14, 0, 2 * math.pi); c.fill()
    ball(c, x0 + w - 70, y0 + 250, 60, kind="tennis" if sport == "tennis" else "padel")
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im)
    mon = e[1].strftime("%B").upper()
    d.text((W // 2, y0 + 90), mon, font=f("InterDisplay-Black.otf", 80), fill=P["bg"], anchor="mm")
    d.text((W // 2, y0 + 330), "DAY", font=f("Inter-ExtraBold.otf", 50), fill=P["bg"], anchor="mm")
    d.text((W // 2, y0 + 500), "1", font=f("InterDisplay-Black.otf", 300), fill=P["bg"], anchor="mm")
    tags = faces(im, ps[:4], [(170 + i * 247, 1470) for i in range(4)], 88, VOLT)
    finish(im, P, P["brand"], f"{e[1].year} IS ON", "The new season starts now.", CREAM, VOLT, P["follow"])
    return im.convert("RGB"), tags


# ── Fim da época (ténis): "Wrapped", blocos de cores com números da época ──
def wrap_stats(year):
    """Números reais da época a partir do archive.json (jogos que acompanhámos)."""
    import json
    try:
        A = json.load(open("archive.json", encoding="utf-8"))
    except (OSError, ValueError):
        return None
    yr = [m for m in A if str(m.get("date", "")).startswith(str(year))]
    if not yr:
        return None
    pl = set(); tn = set()
    for m in yr:
        tn.add(m.get("tournament")); [pl.update(x.strip() for x in (m.get(k) or {}).get("name", "").split("/")) for k in ("p1", "p2")]
    finals = sum(1 for m in yr if (m.get("round") or "").lower() == "final")
    return [("MATCHES", f"{len(yr):,}"), ("PLAYERS", f"{len(pl):,}"), ("TOURNAMENTS", f"{len(tn):,}"), ("FINALS", f"{finals:,}")]


def wrap(sport, e, ps, stats=None):
    stats = stats or wrap_stats(e[1].year)
    P = M.PAL[sport]; s, c = layer(); c.set_source_rgba(*rgb((14, 14, 18))); c.paint()
    cols = [VOLT, (255, 110, 130), (120, 170, 255), (255, 190, 80)]
    blocks = [(80, 640, 440, 360), (560, 640, 440, 260), (80, 1040, 440, 260), (560, 940, 440, 360)]
    for (x, y, w, h), col in zip(blocks, cols):
        c.set_source_rgba(*rgb(col)); c.rectangle(x, y, w, h); c.fill()
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im)
    if not stats:
        return None, []                                                # sem números reais, não sai
    st = stats
    for (x, y, w, h), (lab, val) in zip(blocks, st):
        d.text((x + 30, y + 30), lab, font=f("Inter-ExtraBold.otf", 30), fill=INK)
        d.text((x + 26, y + h - 30), str(val), font=f("InterDisplay-Black.otf", 120 if h > 300 else 96), fill=INK, anchor="ls")
    tags = faces(im, ps[:4], [(170 + i * 247, 1460) for i in range(4)], 92, WHITE)
    finish(im, P, P["brand"], f"{e[1].year}, WRAPPED", "Our season beyond the top 100, in numbers.", WHITE, VOLT, P["follow"])
    return im.convert("RGB"), tags


# ── Finals (padel): troféu grande com holofotes ──
def finals(sport, e, ps):
    P = M.PAL[sport]; s, c = layer(); grad(c, (8, 10, 22), (2, 4, 12)); GOLD = (233, 196, 110)
    for x0 in (160, W - 160):
        g = cairo.LinearGradient(x0, 0, W / 2, 1100); g.add_color_stop_rgba(0, 1, .95, .8, .28); g.add_color_stop_rgba(1, 1, .95, .8, 0)
        c.set_source(g); c.move_to(x0 - 60, 0); c.line_to(x0 + 60, 0); c.line_to(W / 2 + 220, 1150); c.line_to(W / 2 - 220, 1150); c.close_path(); c.fill()
    cx, cy = W / 2, 900
    g = cairo.LinearGradient(cx - 200, 0, cx + 200, 0); g.add_color_stop_rgba(0, *rgb((150, 110, 40))); g.add_color_stop_rgba(.5, *rgb((255, 230, 150))); g.add_color_stop_rgba(1, *rgb((150, 110, 40)))
    c.set_source(g); c.move_to(cx - 200, cy - 230); c.line_to(cx + 200, cy - 230); c.curve_to(cx + 200, cy + 40, cx + 90, cy + 110, cx + 40, cy + 130)
    c.line_to(cx + 40, cy + 230); c.line_to(cx - 40, cy + 230); c.line_to(cx - 40, cy + 130); c.curve_to(cx - 90, cy + 110, cx - 200, cy + 40, cx - 200, cy - 230); c.fill()
    c.set_line_width(26); c.set_source(g); c.arc(cx - 200, cy - 120, 80, math.pi / 2, 3 * math.pi / 2); c.stroke(); c.arc(cx + 200, cy - 120, 80, -math.pi / 2, math.pi / 2); c.stroke()
    c.rectangle(cx - 140, cy + 230, 280, 70); c.fill()
    ball(c, cx, cy - 300, 60, kind="padel")
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s))
    tags = faces(im, ps[:4], [(170 + i * 247, 1440) for i in range(4)], 92, GOLD)
    finish(im, P, P["brand"], "FINALS WEEK", "The best pairs of the year, one last time.", CREAM, GOLD, P["follow"])
    return im.convert("RGB"), tags


# ── Dia da Mulher: lilás, "8 MARCH" gigante ──
def women(sport, e, ps):
    P = M.PAL[sport]; PURPLE, LILAC = (88, 40, 140), (200, 160, 255)
    s, c = layer(); grad(c, (112, 52, 170), (40, 14, 70))
    r = random.Random(8)
    for _ in range(30):
        x, y, rr = r.uniform(0, W), r.uniform(0, H), r.uniform(8, 18); c.set_source_rgba(*rgb(LILAC, r.uniform(.3, .7))); c.move_to(x, y - rr)
        for dx, dy in [(rr * .2, -rr * .2), (rr, 0), (rr * .2, rr * .2), (0, rr), (-rr * .2, rr * .2), (-rr, 0), (-rr * .2, -rr * .2)]: c.line_to(x + dx, y + dy)
        c.close_path(); c.fill()
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im)
    d.text((W // 2, 820), "8", font=f("InterDisplay-Black.otf", 520), fill=(*LILAC, 255), anchor="mm")
    d.text((W // 2, 1080), "MARCH", font=f("InterDisplay-Black.otf", 120), fill=WHITE, anchor="mm")
    tags = faces(im, ps[:4], [(170 + i * 247, 1400) for i in range(4)], 92, LILAC)
    finish(im, P, P["brand"], "WOMEN'S DAY", "Celebrating the women of the tour.", WHITE, LILAC, P["follow"])
    return im.convert("RGB"), tags


# ── Namorados: coração feito de bolas ──
def valentine(sport, e, ps):
    P = M.PAL[sport]; RED, PINK = (220, 40, 70), (255, 170, 190)
    s, c = layer(); grad(c, (120, 10, 40), (50, 4, 18))
    pts = []
    for k in range(28):
        t = 2 * math.pi * k / 28; x = 16 * math.sin(t) ** 3; y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((W / 2 + x * 26, 930 - y * 26))
    for x, y in pts:
        ball(c, x, y, 34, col=(255, 90, 120), seam=WHITE, kind="tennis" if sport == "tennis" else "padel")
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s))
    tags = faces(im, ps[:4], [(W / 2 - 110, 880), (W / 2 + 110, 880), (W / 2 - 110, 1100), (W / 2 + 110, 1100)][:len(ps[:4])], 88, PINK)
    finish(im, P, P["brand"], "HAPPY VALENTINE'S", "To the best partnerships on court.", WHITE, PINK, P["follow"])
    return im.convert("RGB"), tags


# ── Páscoa: ovos pintados como bolas, em tons pastel ──
def easter(sport, e, ps):
    P = M.PAL[sport]; s, c = layer(); grad(c, (250, 240, 220), (236, 220, 200))
    cols = [(190, 225, 120), (255, 190, 200), (170, 210, 255), (255, 220, 140), (210, 180, 255)]
    for i, x in enumerate([180, 360, 540, 720, 900]):
        y = 1720 + (i % 2) * 30
        c.save(); c.translate(x, y); c.scale(.78, 1); g = cairo.RadialGradient(-30, -50, 10, 0, 0, 120)
        g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(.4, *rgb(cols[i])); g.add_color_stop_rgba(1, *rgb(tuple(int(v * .7) for v in cols[i])))
        c.set_source(g); c.arc(0, 0, 110, 0, 2 * math.pi); c.fill(); c.restore()
        c.save(); c.translate(x, y); c.scale(.78, 1); c.arc(0, 0, 110, 0, 2 * math.pi); c.clip(); c.set_source_rgba(1, 1, 1, .95); c.set_line_width(8)
        c.arc(-140, 0, 100, -.9, .9); c.stroke(); c.arc(140, 0, 100, math.pi - .9, math.pi + .9); c.stroke(); c.restore()
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s))
    tags = faces(im, ps[:4], [(330, 900), (750, 900), (330, 1250), (750, 1250)], 150, (190, 225, 120))
    finish(im, P, P["brand"], "HAPPY EASTER", "Enjoy the break. The clay season is close.", P["bg"], (110, 140, 60), P["follow"])
    return im.convert("RGB"), tags


# ── Halloween: bola-abóbora com cara recortada, lua e morcegos ──
def halloween(sport, e, ps):
    P = M.PAL[sport]; ORANGE = (255, 130, 20)
    s, c = layer(); grad(c, (30, 14, 40), (6, 4, 10))
    c.set_source_rgba(1, .96, .8, .9); c.arc(860, 700, 120, 0, 2 * math.pi); c.fill()
    r = random.Random(31)
    for _ in range(9):
        x, y, sz = r.uniform(80, W - 80), r.uniform(620, 1000), r.uniform(30, 60); c.set_source_rgba(0, 0, 0, .9)
        c.move_to(x - sz, y); c.curve_to(x - sz * .6, y - sz * .5, x - sz * .3, y - sz * .1, x, y - sz * .3); c.curve_to(x + sz * .3, y - sz * .1, x + sz * .6, y - sz * .5, x + sz, y)
        c.curve_to(x + sz * .6, y - sz * .1, x + sz * .3, y + sz * .2, x, y); c.curve_to(x - sz * .3, y + sz * .2, x - sz * .6, y - sz * .1, x - sz, y); c.fill()
    cx, cy, R = W / 2, 1050, 230
    ball(c, cx, cy, R, col=ORANGE, seam=(255, 200, 120), kind="tennis" if sport == "tennis" else "padel")
    c.set_source_rgba(.1, .05, 0, .95)
    for sx in (-1, 1): c.move_to(cx + sx * 90, cy - 70); c.line_to(cx + sx * 40, cy - 10); c.line_to(cx + sx * 140, cy - 10); c.close_path(); c.fill()
    c.move_to(cx - 150, cy + 60)
    for k in range(7): c.line_to(cx - 150 + k * 50 + 25, cy + (95 if k % 2 == 0 else 60))
    c.line_to(cx + 150, cy + 60); c.curve_to(cx + 100, cy + 170, cx - 100, cy + 170, cx - 150, cy + 60); c.fill()
    im = Image.new("RGBA", (W, H)); im.alpha_composite(M.to_pil(s))
    tags = faces(im, ps[:4], [(170 + i * 247, 1450) for i in range(4)], 92, ORANGE)
    finish(im, P, P["brand"], "HAPPY HALLOWEEN", "The scariest thing on tour: a third-set tiebreak.", WHITE, ORANGE, P["follow"])
    return im.convert("RGB"), tags


DRAW = {"slam": slam, "season": season, "wrap": wrap, "finals": finals, "women": women, "valentine": valentine, "easter": easter, "halloween": halloween}
