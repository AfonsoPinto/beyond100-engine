"""Stories das épocas v3 (22/12/2026, Afonso: "consegues muito, muito melhor"). Linguagem das contas desportivas de topo:
foto do jogador a toda a altura com tratamento de cor da época (duotone + grão), tipografia de cartaz própria de cada
época (fontes abertas SIL OFL em fonts/display), formas grandes que dão o tema e uma tira com mais 3 jogadores.
Tudo desenhado por código, sem IA; fotos reais; jogadores marcados. 1080x1920 (zona segura 230–1640)."""
import math, os, random
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageOps, ImageFilter, ImageChops

from especiais import natal as M

W, H = 1080, 1920
DF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "display")
CREAM, VOLT, WHITE, INK = M.CREAM, M.VOLT, (255, 255, 255), (14, 14, 16)
rgb = M.rgb


def F(name, size):
    from PIL import ImageFont
    p = os.path.join(DF, name)
    if name.startswith(("Inter", "InterDisplay")):
        return M.f(name, size)
    fnt = ImageFont.truetype(p, size)
    if name in ("PlayfairDisplay.ttf", "Fredoka.ttf"):
        try:
            axes = fnt.get_variation_axes(); vals = []
            for a in axes:
                nm = a.get("name", b"")
                nm = nm.decode() if isinstance(nm, bytes) else str(nm)
                vals.append(min(a["maximum"], 800) if "eight" in nm.lower() or "wght" in nm.lower() else a.get("default", a["maximum"]))
            fnt.set_variation_by_axes(vals)
        except Exception:
            pass
    return fnt


def fit_font(d, text, name, size, maxw):
    while size > 30 and d.textlength(text, font=F(name, size)) > maxw:
        size -= 4
    return F(name, size)


def hero(photo, dark, light, mix=.82, focus=.3):
    """Foto a toda a página com duotone (sombra→luz) e grão de filme."""
    ph = Image.open(photo).convert("RGB"); sc = max(W / ph.width, H / ph.height)
    ph = ph.resize((int(ph.width * sc) + 1, int(ph.height * sc) + 1), Image.LANCZOS)
    x = (ph.width - W) // 2; y = max(0, int((ph.height - H) * focus)); ph = ph.crop((x, y, x + W, y + H))
    g = ImageOps.autocontrast(ph.convert("L"), cutoff=1)
    duo = ImageOps.colorize(g, dark, light)
    im = Image.blend(ph, duo, mix)
    r = random.Random(7); noise = Image.effect_noise((W // 2, H // 2), 38).resize((W, H)).convert("RGB")
    return ImageChops.soft_light(im, noise).convert("RGBA")


def shade(im, col, top=.0, bottom=.92, start=.42):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    g = cairo.LinearGradient(0, H * start, 0, H); g.add_color_stop_rgba(0, *rgb(col, 0)); g.add_color_stop_rgba(1, *rgb(col, bottom)); c.set_source(g); c.paint()
    g2 = cairo.LinearGradient(0, 0, 0, 520); g2.add_color_stop_rgba(0, *rgb(col, .78)); g2.add_color_stop_rgba(1, *rgb(col, top)); c.set_source(g2); c.rectangle(0, 0, W, 520); c.fill()
    im.alpha_composite(M.to_pil(s))


def strip(im, ps, y, ring, label_col, tags):
    """Tira com mais 3 jogadores (fotos quadradas arredondadas + @)."""
    d = ImageDraw.Draw(im); n = len(ps)
    if not n:
        return
    sz, gap = 190, 34; x0 = (W - (n * sz + (n - 1) * gap)) // 2
    for i, p in enumerate(ps):
        x = x0 + i * (sz + gap)
        a = ImageOps.fit(Image.open(p["photo"]).convert("RGB"), (sz, sz), centering=(.55, .4))
        m = Image.new("L", (sz, sz), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, sz - 1, sz - 1], radius=28, fill=255)
        d.rounded_rectangle([x - 6, y - 6, x + sz + 6, y + sz + 6], radius=32, fill=ring); im.paste(a, (x, y), m)
        h = p["handle"]; fs = 24
        while d.textlength(h, font=M.f("Inter-Bold.otf", fs)) > sz + 20 and fs > 16: fs -= 1
        d.text((x + sz // 2, y + sz + 22), h, font=M.f("Inter-Bold.otf", fs), fill=label_col, anchor="mt")
        tags.append({"username": h.lstrip("@"), "x": round((x + sz / 2) / W, 3), "y": round((y + sz / 2) / H, 3)})


def hero_tag(p, y=.42):
    return {"username": p["handle"].lstrip("@"), "x": .5, "y": y}


def name_line(d, p, y, col, font="Inter-ExtraBold.otf"):
    d.text((80, y), p["handle"], font=M.f(font, 30), fill=col)


def brand(d, P, col, y=250):
    d.text((80, y), P["brand"], font=M.f("Inter-ExtraBold.otf", 30), fill=col)
    d.text((W - 80, y), P["follow"], font=M.f("Inter-SemiBold.otf", 28), fill=col, anchor="ra")


# ───────────────────────────── Grand Slams ─────────────────────────────
SLAM = {  # sombra, luz, cor de destaque, linhas 1 e 2 do título, fonte, local
    "ao": ((6, 22, 70), (70, 170, 255), (0, 200, 255), ("AUSTRALIAN", "OPEN"), "Anton.ttf", "MELBOURNE · HARD COURT"),
    "rg": ((60, 20, 8), (235, 130, 70), (255, 150, 90), ("ROLAND", "GARROS"), "DMSerifDisplay.ttf", "PARIS · CLAY"),
    "wim": ((10, 40, 18), (190, 230, 170), (150, 90, 200), ("WIMBLEDON", ""), "DMSerifDisplay.ttf", "LONDON · GRASS"),
    "uso": ((6, 16, 50), (110, 170, 255), (255, 220, 60), ("US", "OPEN"), "Anton.ttf", "NEW YORK · HARD COURT")}


def slam(sport, e, ps):
    key = e[0].split("-")[1]; dark, light, acc, (l1, l2), fnt, where = SLAM[key]; P = M.PAL[sport]
    im = hero(ps[0]["photo"], dark, light); shade(im, dark)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.set_source_rgba(1, 1, 1, .22); c.set_line_width(5)                # linhas do court em perspetiva por cima da foto
    vx, vy = W / 2, 520
    for xb in (-80, 180, W - 180, W + 80):
        c.move_to(vx + (xb - vx) * .18, vy); c.line_to(xb, H); c.stroke()
    for t in (.32, .62):
        y = vy + (H - vy) * t; w2 = (W / 2 + 80) * (.18 + .82 * t)
        c.move_to(vx - w2, y); c.line_to(vx + w2, y); c.stroke()
    im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im)
    brand(d, P, WHITE)
    d.rounded_rectangle([80, 330, 360, 392], radius=31, fill=acc); d.text((220, 361), "SLAM WEEK", font=M.f("Inter-ExtraBold.otf", 28), fill=INK, anchor="mm")
    y = 930
    f1 = fit_font(d, l1, fnt, 230 if fnt == "Anton.ttf" else 190, W - 150)
    d.text((74, y), l1, font=f1, fill=WHITE, anchor="ls")
    if l2:
        f2 = fit_font(d, l2, fnt, 260 if fnt == "Anton.ttf" else 210, W - 150); y2 = y + (f2.size * (.92 if fnt == "Anton.ttf" else .95))
        d.text((74, y2), l2, font=f2, fill=acc, anchor="ls"); y = y2
    d.text((80, y + 40), where, font=M.f("Inter-ExtraBold.otf", 30), fill=WHITE)
    d.text((80, y + 84), "Follow the players beyond the top 100,", font=M.f("Inter-SemiBold.otf", 34), fill=WHITE)
    d.text((80, y + 126), "from the qualifying to the main draw.", font=M.f("Inter-SemiBold.otf", 34), fill=WHITE)
    tags = [hero_tag(ps[0])]; strip(im, ps[1:4], max(1400, int(y + 190)), acc, WHITE, tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Início da época ─────────────────────────────
def season(sport, e, ps):
    P = M.PAL[sport]; im = hero(ps[0]["photo"], P["bg"], (225, 245, 150)); shade(im, P["bg"])
    d = ImageDraw.Draw(im); brand(d, P, VOLT)
    o = Image.new("L", (W, H), 0); od = ImageDraw.Draw(o); fo = F("Anton.ttf", 640)
    od.text((W // 2, 640), "DAY 1", font=fit_font(od, "DAY 1", "Anton.ttf", 640, W - 60), fill=255, anchor="mm")
    edge = o.filter(ImageFilter.MaxFilter(9)); ring = ImageChops.subtract(edge, o)
    im.paste(Image.new("RGB", (W, H), VOLT), (0, 0), ring)
    d.text((80, 1060), f"THE {e[1].year}", font=F("Anton.ttf", 170), fill=CREAM, anchor="ls")
    d.text((80, 1220), "SEASON IS ON", font=fit_font(d, "SEASON IS ON", "Anton.ttf", 170, W - 160), fill=VOLT, anchor="ls")
    d.text((80, 1262), "Every result, every day, beyond the top 100." if sport == "tennis" else "Premier Padel and the FIP Tour are back.",
           font=M.f("Inter-SemiBold.otf", 34), fill=CREAM)
    tags = [hero_tag(ps[0], .3)]; strip(im, ps[1:4], 1400, VOLT, CREAM, tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Wrapped (fim de época, ténis) ─────────────────────────────
def wrap_stats(year):
    import json
    try:
        A = json.load(open("archive.json", encoding="utf-8"))
    except (OSError, ValueError):
        return None
    yr = [m for m in A if str(m.get("date", "")).startswith(str(year))]
    if not yr:
        return None
    pl, tn = set(), set()
    for m in yr:
        tn.add(m.get("tournament"))
        for k in ("p1", "p2"):
            pl.update(x.strip() for x in ((m.get(k) or {}).get("name") or "").split("/") if x.strip())
    fin = sum(1 for m in yr if (m.get("round") or "").lower() == "final")
    return [("MATCHES", f"{len(yr):,}"), ("PLAYERS", f"{len(pl):,}"), ("TOURNAMENTS", f"{len(tn):,}"), ("FINALS", f"{fin:,}")]


def wrap(sport, e, ps, stats=None):
    stats = stats or wrap_stats(e[1].year)
    if not stats:
        return None, []
    P = M.PAL[sport]
    q = Image.new("RGB", (W // 4, H // 4), (18, 10, 40)); qd = ImageDraw.Draw(q)    # malha de cor desfocada
    for (x, y, r, col) in ((60, 80, 130, (255, 70, 120)), (230, 160, 150, (90, 60, 255)), (80, 330, 160, (20, 200, 160)), (220, 420, 140, (255, 170, 40))):
        qd.ellipse([x - r, y - r, x + r, y + r], fill=col)
    im = q.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BICUBIC).convert("RGBA")
    noise = Image.effect_noise((W // 2, H // 2), 30).resize((W, H)).convert("RGB"); im = ImageChops.soft_light(im.convert("RGB"), noise).convert("RGBA")
    d = ImageDraw.Draw(im); brand(d, P, WHITE)
    d.text((80, 520), f"{e[1].year}", font=F("Anton.ttf", 300), fill=WHITE, anchor="ls")
    d.text((80, 660), "WRAPPED", font=F("Anton.ttf", 150), fill=INK, anchor="ls")
    for i, (lab, val) in enumerate(stats):
        x, y = 80 + (i % 2) * 470, 720 + (i // 2) * 270
        d.rounded_rectangle([x, y, x + 450, y + 240], radius=30, fill=(255, 255, 255, 235))
        d.text((x + 34, y + 30), lab, font=M.f("Inter-ExtraBold.otf", 28), fill=(90, 60, 160))
        d.text((x + 30, y + 210), val, font=fit_font(d, val, "Anton.ttf", 130, 390), fill=INK, anchor="ls")
    tags = []; strip(im, ps[:3], 1400, WHITE, WHITE, tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Finals (padel) ─────────────────────────────
def finals(sport, e, ps):
    P = M.PAL[sport]; GOLD = (236, 196, 110)
    im = hero(ps[0]["photo"], (14, 10, 4), (255, 226, 150)); shade(im, (8, 6, 2))
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    for x0 in (120, W - 120):
        g = cairo.LinearGradient(x0, 0, W / 2, 1000); g.add_color_stop_rgba(0, 1, .92, .7, .35); g.add_color_stop_rgba(1, 1, .92, .7, 0)
        c.set_source(g); c.move_to(x0 - 70, 0); c.line_to(x0 + 70, 0); c.line_to(W / 2 + 260, 1050); c.line_to(W / 2 - 260, 1050); c.close_path(); c.fill()
    im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im); brand(d, P, GOLD)
    m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m); fo = fit_font(md, "FINALS", "Anton.ttf", 330, W - 120)
    md.text((W // 2, 1040), "FINALS", font=fo, fill=255, anchor="ms")
    gg = Image.new("RGB", (W, H)); gd = ImageDraw.Draw(gg)
    for y in range(H): t = y / H; gd.line([(0, y), (W, y)], fill=(int(255 - 60 * t), int(236 - 90 * t), int(170 - 120 * t)))
    im.paste(gg, (0, 0), m)
    d.text((W // 2, 1110), "WEEK", font=F("Anton.ttf", 110), fill=WHITE, anchor="ms")
    d.rounded_rectangle([W // 2 - 360, 1150, W // 2 + 360, 1222], radius=36, fill=(0, 0, 0, 170))
    d.text((W // 2, 1186), "The best pairs of the year, one last time.", font=M.f("Inter-SemiBold.otf", 34), fill=GOLD, anchor="mm")
    tags = [hero_tag(ps[0], .3)]; strip(im, ps[1:4], 1400, GOLD, GOLD, tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Dia da Mulher ─────────────────────────────
def women(sport, e, ps):
    P = M.PAL[sport]; LIL = (205, 165, 255)
    im = hero(ps[0]["photo"], (40, 8, 70), (240, 200, 255)); shade(im, (34, 6, 60))
    o = Image.new("L", (W, H), 0); od = ImageDraw.Draw(o); od.text((W - 30, 1010), "8", font=F("Anton.ttf", 760), fill=255, anchor="rs")
    ring = ImageChops.subtract(o.filter(ImageFilter.MaxFilter(11)), o)
    im.paste(Image.new("RGB", (W, H), LIL), (0, 0), ring)
    d = ImageDraw.Draw(im); brand(d, P, LIL)
    d.text((80, 1150), "8 MARCH", font=F("Anton.ttf", 120), fill=LIL, anchor="ls")
    d.text((80, 1290), "Women's Day", font=F("PlayfairDisplay.ttf", 130), fill=WHITE, anchor="ls")
    d.text((82, 1322), "Celebrating the women of the tour.", font=M.f("Inter-SemiBold.otf", 34), fill=WHITE)
    tags = [hero_tag(ps[0], .3)]; strip(im, ps[1:4], 1420, LIL, WHITE, tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Namorados: foto dentro de um coração ─────────────────────────────
def heart_mask(cx, cy, s):
    m = Image.new("L", (W, H), 0); pts = []
    for k in range(360):
        t = 2 * math.pi * k / 360; x = 16 * math.sin(t) ** 3; y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s, cy - y * s))
    ImageDraw.Draw(m).polygon(pts, fill=255); return m


def valentine(sport, e, ps):
    P = M.PAL[sport]; RED, PINK = (210, 20, 60), (255, 190, 205)
    bg = Image.new("RGB", (W, H)); bd = ImageDraw.Draw(bg)
    for y in range(H): t = y / H; bd.line([(0, y), (W, y)], fill=(int(255 - 40 * t), int(90 - 60 * t), int(120 - 70 * t)))
    im = bg.convert("RGBA")
    m = heart_mask(W / 2, 800, 27); bb = m.getbbox()
    ph = Image.new("RGB", (W, H)); ph.paste(ImageOps.fit(Image.open(ps[0]["photo"]).convert("RGB"), (bb[2] - bb[0], bb[3] - bb[1]), centering=(.5, .3)), (bb[0], bb[1]))
    glow = m.filter(ImageFilter.GaussianBlur(30))
    im.paste(Image.new("RGB", (W, H), (255, 230, 236)), (0, 0), glow.point(lambda v: v * .6))
    im.paste(ph, (0, 0), m)
    ring = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(15)), m); im.paste(Image.new("RGB", (W, H), WHITE), (0, 0), ring)
    d = ImageDraw.Draw(im); brand(d, P, WHITE)
    d.text((W // 2, 1385), "Happy Valentine's", font=fit_font(d, "Happy Valentine's", "Pacifico.ttf", 120, W - 120), fill=WHITE, anchor="ms")
    d.text((W // 2, 1452), "To the best partnerships on court.", font=M.f("Inter-SemiBold.otf", 32), fill=WHITE, anchor="ma")
    tags = [hero_tag(ps[0], .42)]
    rest = ps[1:4]; d2 = ImageDraw.Draw(im)
    for i, p in enumerate(rest):                                            # mini corações com os outros jogadores
        cx = W / 2 + (i - (len(rest) - 1) / 2) * 250; mm = heart_mask(cx, 1600, 6.5)
        a = ImageOps.fit(Image.open(p["photo"]).convert("RGB"), (W, H), centering=(.5, .4))
        sub = Image.new("RGB", (W, H)); sub.paste(ImageOps.fit(Image.open(p["photo"]).convert("RGB"), (220, 220), centering=(.55, .4)), (int(cx - 110), 1490))
        im.paste(sub, (0, 0), mm); im.paste(Image.new("RGB", (W, H), WHITE), (0, 0), ImageChops.subtract(mm.filter(ImageFilter.MaxFilter(7)), mm))
        tags.append({"username": p["handle"].lstrip("@"), "x": round(cx / W, 3), "y": round(1600 / H, 3)})
    return im.convert("RGB"), tags


# ───────────────────────────── Páscoa: foto dentro de um ovo-bola ─────────────────────────────
def easter(sport, e, ps):
    P = M.PAL[sport]; GREEN = (120, 170, 60)
    im = Image.new("RGBA", (W, H), (250, 242, 226, 255)); d = ImageDraw.Draw(im)
    r = random.Random(3); cols = [(255, 200, 210), (190, 225, 255), (255, 228, 150), (205, 240, 180), (225, 205, 255)]
    for _ in range(26):
        x, y, s = r.uniform(0, W), r.uniform(240, H), r.uniform(26, 60); col = r.choice(cols)
        d.ellipse([x - s * .78, y - s, x + s * .78, y + s], fill=col)
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse([W / 2 - 310, 340, W / 2 + 310, 1140], fill=255)
    ph = hero(ps[0]["photo"], (60, 80, 30), (255, 250, 230), mix=.2)
    sh = m.filter(ImageFilter.GaussianBlur(24)); im.paste(Image.new("RGB", (W, H), (200, 180, 150)), (18, 26), sh.point(lambda v: v * .5))
    im.paste(ph, (0, 0), m)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); c.save(); c.translate(W / 2, 740); c.scale(310, 400)
    c.arc(0, 0, 1, 0, 2 * math.pi); c.clip(); c.set_source_rgba(1, 1, 1, .9); c.set_line_width(.03)
    c.arc(-1.32, 0, .88, -.95, .95); c.stroke(); c.arc(1.32, 0, .88, math.pi - .95, math.pi + .95); c.stroke(); c.restore()
    im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im); brand(d, P, GREEN)
    d.text((W // 2, 1290), "Happy Easter", font=fit_font(d, "Happy Easter", "Fredoka.ttf", 150, W - 120), fill=P["bg"], anchor="ms")
    d.text((W // 2, 1312), "Enjoy the break. The clay season is close.", font=M.f("Inter-SemiBold.otf", 34), fill=GREEN, anchor="ma")
    tags = [hero_tag(ps[0], .38)]; strip(im, ps[1:4], 1400, GREEN, P["bg"], tags)
    return im.convert("RGB"), tags


# ───────────────────────────── Halloween ─────────────────────────────
def bat(c, x, y, z, rot=0):
    """Silhueta de morcego: corpo, orelhas e asas com três recortes em baixo."""
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(z, z); c.set_source_rgba(.02, .01, 0, .95)
    for sx in (-1, 1):
        c.move_to(0, -.05)
        c.curve_to(sx * .25, -.32, sx * .6, -.42, sx * 1.0, -.30)          # bordo de cima até à ponta
        c.curve_to(sx * .88, -.10, sx * .86, .02, sx * .80, .10)           # ponta para baixo
        for a, b in ((.80, .58), (.58, .36), (.36, .12)):                  # três recortes
            c.curve_to(sx * (a - .04), -.02, sx * (b + .04), -.02, sx * b, .12)
        c.line_to(0, .10); c.close_path(); c.fill()
    c.move_to(-.09, -.02); c.line_to(-.11, -.24); c.line_to(-.03, -.12); c.line_to(.03, -.12); c.line_to(.11, -.24); c.line_to(.09, -.02)
    c.curve_to(.10, .22, -.10, .22, -.09, -.02); c.fill(); c.restore()


def halloween(sport, e, ps):
    P = M.PAL[sport]; ORANGE = (255, 128, 20)
    im = hero(ps[0]["photo"], (10, 4, 2), (255, 150, 40)); shade(im, (8, 3, 1), top=.2)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    g = cairo.RadialGradient(900, 420, 50, 900, 420, 300); g.add_color_stop_rgba(0, 1, .95, .8, .95); g.add_color_stop_rgba(.35, 1, .9, .7, .55); g.add_color_stop_rgba(1, 1, .9, .7, 0)
    c.set_source(g); c.arc(900, 420, 300, 0, 2 * math.pi); c.fill()
    r = random.Random(13)
    for _ in range(11):
        a = r.uniform(1.6, 3.6); rr = r.uniform(200, 330); x, y, z = 900 + rr * math.cos(a), 470 + rr * math.sin(a) * .9, r.uniform(20, 44); c.set_source_rgba(0, 0, 0, .92)
        bat(c, x, y, z, r.uniform(-.25, .25))
    im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im); brand(d, P, ORANGE)
    d.text((80, 1060), "HAPPY", font=F("Creepster.ttf", 200), fill=ORANGE, anchor="ls")
    d.text((80, 1250), "HALLOWEEN", font=fit_font(d, "HALLOWEEN", "Creepster.ttf", 210, W - 160), fill=WHITE, anchor="ls")
    d.text((82, 1290), "The scariest thing on tour: a third-set tiebreak.", font=M.f("Inter-SemiBold.otf", 32), fill=ORANGE)
    tags = [hero_tag(ps[0], .4)]; strip(im, ps[1:4], 1400, ORANGE, WHITE, tags)
    return im.convert("RGB"), tags


DRAW = {"slam": slam, "season": season, "wrap": wrap, "finals": finals, "women": women, "valentine": valentine, "easter": easter, "halloween": halloween}
