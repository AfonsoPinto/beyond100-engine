"""Especial de Natal 2026 v2 — "Thank you, 2026". Cairo (formas, luzes, árvore de bolas) + PIL (texto, fotos)."""
import math, random, os
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

FD = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "fonts") + "/"
W, H = 1080, 1350
PAL = {"tennis": dict(bg=(7, 30, 23), mid=(16, 64, 49), brand="BEYOND100", follow="@beyond100.tennis"),
       "padel": dict(bg=(5, 22, 40), mid=(14, 52, 86), brand="BEYOND PADEL", follow="@beyond100.padel")}
VOLT, CREAM, GOLD, WARM = (217, 242, 61), (247, 242, 230), (236, 199, 108), (255, 214, 140)


def f(n, s): return ImageFont.truetype(FD + n, s)
def rgb(c, a=1.0): return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def to_pil(s):
    s.flush()
    return Image.frombuffer("RGBA", (s.get_width(), s.get_height()), bytes(s.get_data()), "raw", "BGRA", 0, 1).copy()


def bokeh(sport, seed, n=22):
    """Luzes desfocadas (feitas a 1/4 e ampliadas)."""
    q = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0)); d = ImageDraw.Draw(q); r = random.Random(seed)
    for _ in range(n):
        x, y, rad = r.uniform(0, W / 4), r.uniform(0, H / 4), r.uniform(6, 22)
        c = r.choice([WARM, GOLD, VOLT, CREAM]); a = int(r.uniform(25, 70))
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=c + (a,))
    return q.filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BICUBIC)


def lights(c, y0, y1, sag, n, seed, phase=0):
    """Fio de luzes de ponta a ponta (catenária) com lâmpadas e brilho. Devolve a função y(x) do fio."""
    yx = lambda x: y0 + (y1 - y0) * x / W + sag * 4 * (x / W) * (1 - x / W)
    c.set_source_rgba(*rgb(CREAM, 0.45)); c.set_line_width(2.2)
    c.move_to(-10, yx(-10))
    for x in range(0, W + 20, 20): c.line_to(x, yx(x))
    c.stroke()
    cols = [VOLT, WARM, CREAM, GOLD]
    for k in range(n):
        x = (k + 0.5 + phase) * W / n; y = yx(x) + 4; col = cols[(k + seed) % 4]
        g = cairo.RadialGradient(x, y + 12, 0, x, y + 12, 38); g.add_color_stop_rgba(0, *rgb(col, 0.55)); g.add_color_stop_rgba(1, *rgb(col, 0))
        c.set_source(g); c.arc(x, y + 12, 38, 0, 2 * math.pi); c.fill()
        c.set_source_rgba(*rgb(GOLD)); c.rectangle(x - 4, y - 2, 8, 8); c.fill()
        c.save(); c.translate(x, y + 14); c.scale(0.72, 1); c.set_source_rgba(*rgb(col)); c.arc(0, 0, 10, 0, 2 * math.pi); c.fill(); c.restore()
    return yx


def ball(c, x, y, r, sport, kind="ball"):
    if kind == "ball":
        g = cairo.RadialGradient(x - r * .38, y - r * .4, r * .08, x, y, r * 1.02)
        g.add_color_stop_rgba(0, .96, 1, .62, 1); g.add_color_stop_rgba(.55, *rgb(VOLT)); g.add_color_stop_rgba(1, *rgb((128, 156, 16)))
        c.set_source(g); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
        c.save(); c.arc(x, y, r, 0, 2 * math.pi); c.clip(); c.set_source_rgba(1, 1, 1, .92); c.set_line_width(max(2.5, r * .075))
        if sport == "tennis":
            c.arc(x - r * 1.28, y, r * .88, -.95, .95); c.stroke(); c.arc(x + r * 1.28, y, r * .88, math.pi - .95, math.pi + .95); c.stroke()
        else:
            c.arc(x - r * .2, y + r * 1.55, r * 1.2, math.pi + .8, 2 * math.pi - .55); c.stroke()
        c.restore()
    else:                                               # bola de Natal dourada / creme
        col = GOLD if kind == "gold" else CREAM
        g = cairo.RadialGradient(x - r * .4, y - r * .4, r * .05, x, y, r); g.add_color_stop_rgba(0, 1, 1, 1, 1); g.add_color_stop_rgba(.35, *rgb(col)); g.add_color_stop_rgba(1, *rgb(tuple(int(v * .62) for v in col)))
        c.set_source(g); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
        c.set_source_rgba(1, 1, 1, .5); c.set_line_width(2); c.arc(x, y, r * .7, math.pi * 1.1, math.pi * 1.45); c.stroke()


def star(c, x, y, R):
    g = cairo.RadialGradient(x, y, 0, x, y, R * 3.2); g.add_color_stop_rgba(0, *rgb(VOLT, .55)); g.add_color_stop_rgba(1, *rgb(VOLT, 0))
    c.set_source(g); c.arc(x, y, R * 3.2, 0, 2 * math.pi); c.fill()
    c.set_source_rgba(*rgb(VOLT)); c.move_to(x, y - R)
    for k in range(1, 10):
        a = -math.pi / 2 + k * math.pi / 5; rr = R if k % 2 == 0 else R * .44
        c.line_to(x + rr * math.cos(a), y + rr * math.sin(a))
    c.close_path(); c.fill()


def tree(c, cx, top, r, sport):
    """Árvore de Natal feita de bolas: 5 filas (1..5), com algumas bolas douradas/creme."""
    gap = r * 2.08; rows = 5; special = {(2, 0): "gold", (3, 2): "cream", (4, 1): "gold", (4, 4): "cream", (1, 1): "cream"}
    for i in range(rows):
        y = top + i * r * 1.82
        for j in range(i + 1):
            x = cx + (j - i / 2) * gap
            c.set_source_rgba(0, 0, 0, .28); c.arc(x + 3, y + 7, r, 0, 2 * math.pi); c.fill()
            ball(c, x, y, r, sport, special.get((i, j), "ball"))
    yb = top + (rows - 1) * r * 1.82 + r + 6
    c.set_source_rgba(*rgb(GOLD)); c.rectangle(cx - r * .45, yb, r * .9, r * .9); c.fill()
    star(c, cx, top - r * 1.45, r * .78)


def flake(c, x, y, R, a=.3, lw=3):
    c.save(); c.translate(x, y); c.set_source_rgba(*rgb(CREAM, a)); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(6):
        c.save(); c.rotate(k * math.pi / 3); c.move_to(0, 0); c.line_to(0, -R)
        for t in (.45, .72):
            c.move_to(0, -R * t); c.line_to(R * .22, -R * t - R * .18); c.move_to(0, -R * t); c.line_to(-R * .22, -R * t - R * .18)
        c.stroke(); c.restore()
    c.restore()


def snow(c, n, seed, a=.2):
    r = random.Random(seed)
    for _ in range(n):
        c.set_source_rgba(*rgb(CREAM, a * r.uniform(.4, 1))); c.arc(r.uniform(0, W), r.uniform(0, H), r.choice([1.5, 2, 2.8, 3.6]), 0, 2 * math.pi); c.fill()


def bg(sport, seed):
    P = PAL[sport]; im = Image.new("RGBA", (W, H)); s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    g = cairo.RadialGradient(W * .7, H * .55, 50, W * .6, H * .5, H * .95); g.add_color_stop_rgba(0, *rgb(P["mid"])); g.add_color_stop_rgba(1, *rgb(P["bg"]))
    c.set_source(g); c.paint(); base = to_pil(s); base.alpha_composite(bokeh(sport, seed)); return base


def layer():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); return s, cairo.Context(s)


def cover(sport, out):
    P = PAL[sport]; im = bg(sport, 3); s, c = layer()
    snow(c, 120, 1); flake(c, 110, 1060, 40, .2); flake(c, 1000, 610, 26, .18)
    lights(c, 70, 50, 70, 9, 0)
    tree(c, 790, 700, 52, sport)
    im.alpha_composite(to_pil(s)); im = im.convert("RGB"); d = ImageDraw.Draw(im)
    d.text((80, 205), P["brand"], font=f("Inter-ExtraBold.otf", 30), fill=VOLT)
    d.text((80, 245), "SEASON'S GREETINGS", font=f("Inter-SemiBold.otf", 26), fill=CREAM)
    d.text((74, 330), "MERRY", font=f("InterDisplay-Black.otf", 172), fill=CREAM)
    d.text((74, 490), "XMAS,", font=f("InterDisplay-Black.otf", 172), fill=CREAM)
    d.text((70, 650), "2026.", font=f("InterDisplay-Black.otf", 172), fill=VOLT)
    for i, ln in enumerate(["From the courts", "beyond the top 100", "to your holidays."] if sport == "tennis" else ["From every court", "on the tour", "to your holidays."]):
        d.text((82, 900 + i * 50), ln, font=f("Inter-SemiBold.otf", 38), fill=CREAM)
    d.rounded_rectangle([80, 1160, 300, 1228], radius=34, fill=VOLT)
    d.text((190, 1194), "SWIPE  →", font=f("Inter-ExtraBold.otf", 26), fill=P["bg"], anchor="mm")
    d.text((W - 80, 225), P["follow"], font=f("Inter-SemiBold.otf", 26), fill=CREAM, anchor="rm")
    im.save(out, quality=93)


def fit_photo(path, focus=0.25):
    ph = Image.open(path).convert("RGB"); sc = max(W / ph.width, H / ph.height)
    ph = ph.resize((int(ph.width * sc) + 1, int(ph.height * sc) + 1), Image.LANCZOS)
    y = max(0, int((ph.height - H) * focus)); x = (ph.width - W) // 2
    return ph.crop((x, y, x + W, y + H)).convert("RGBA")


def player(sport, photo, first, last, handle, credit, n, total, out):
    P = PAL[sport]; im = fit_photo(photo); s, c = layer()
    g = cairo.LinearGradient(0, H * .45, 0, H); g.add_color_stop_rgba(0, *rgb(P["bg"], 0)); g.add_color_stop_rgba(.5, *rgb(P["bg"], .8)); g.add_color_stop_rgba(1, *rgb(P["bg"], .98))
    c.set_source(g); c.paint()
    g2 = cairo.LinearGradient(0, 0, 0, 330); g2.add_color_stop_rgba(0, *rgb(P["bg"], .75)); g2.add_color_stop_rgba(1, *rgb(P["bg"], 0)); c.set_source(g2); c.rectangle(0, 0, W, 330); c.fill()
    snow(c, 50, n + 11, .28)
    yx = lights(c, 60, 95, 60, 8, n, .25)
    # etiqueta pendurada do fio de luzes
    _m = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    tw = int(max(_m.textlength("MERRY XMAS", font=f("InterDisplay-Black.otf", 44)), _m.textlength(handle, font=f("Inter-Bold.otf", 27))) + 110)
    tx, ty, th = 80, 170, 122; hx = tx + 34
    c.set_source_rgba(*rgb(CREAM, .7)); c.set_line_width(2.4); c.move_to(hx, yx(hx) + 8); c.line_to(hx, ty + th / 2 - 10); c.stroke()
    c.save(); c.translate(tx, ty); c.rotate(math.radians(-2.5))
    c.set_source_rgba(0, 0, 0, .3); c.move_to(48, 6); c.line_to(tw + 6, 6); c.line_to(tw + 6, th + 6); c.line_to(48, th + 6); c.line_to(6, th / 2 + 6); c.close_path(); c.fill()
    c.set_source_rgba(*rgb(VOLT)); c.move_to(46, 0); c.line_to(tw, 0); c.line_to(tw, th); c.line_to(46, th); c.line_to(0, th / 2); c.close_path(); c.fill()
    c.set_source_rgba(*rgb(P["bg"])); c.arc(34, th / 2, 10, 0, 2 * math.pi); c.fill()
    c.restore()
    im.alpha_composite(to_pil(s))
    t = Image.new("RGBA", (tw + 40, th + 40), (0, 0, 0, 0)); td = ImageDraw.Draw(t)
    td.text((70, 18), "MERRY XMAS", font=f("InterDisplay-Black.otf", 44), fill=P["bg"]); td.text((72, 72), handle, font=f("Inter-Bold.otf", 27), fill=P["bg"])
    t = t.rotate(2.5, resample=Image.BICUBIC, center=(0, th / 2)); im.alpha_composite(t, (tx, ty))
    im = im.convert("RGB"); d = ImageDraw.Draw(im)
    d.text((80, 905), first.upper(), font=f("InterDisplay-Black.otf", 62), fill=VOLT)
    sz = 156
    while d.textlength(last.upper(), font=f("InterDisplay-Black.otf", sz)) > W - 160: sz -= 4
    d.text((76, 968), last.upper(), font=f("InterDisplay-Black.otf", sz), fill=CREAM)
    d.text((82, 968 + sz + 24), "Wishing you a great 2027 season.", font=f("Inter-SemiBold.otf", 36), fill=CREAM)
    d.text((80, 1272), P["follow"], font=f("Inter-SemiBold.otf", 26), fill=VOLT)
    d.text((W - 80, 1272), credit, font=f("Inter-Medium.otf", 22), fill=CREAM, anchor="ra")
    im.save(out, quality=93)


def initials(name): p = name.split(); return (p[0][0] + (p[-1][0] if len(p) > 1 else "")).upper()


def closing(sport, people, out):
    """people: [(handle, nome, foto|None)] → cada um é uma bola de Natal pendurada (foto redonda ou iniciais)."""
    P = PAL[sport]; im = bg(sport, 21); s, c = layer()
    snow(c, 110, 5); flake(c, 990, 1120, 30, .2)
    yx = lights(c, 60, 80, 55, 9, 2)
    n = len(people); per = 3 if n > 4 else (2 if n == 4 else n); rows = [people[i:i + per] for i in range(0, n, per)]
    R = 92; slots = []
    for ri, row in enumerate(rows):
        for k, p in enumerate(row):
            x = W * (k + 1) / (len(row) + 1); y = 640 + ri * 300 + (k % 2) * 34
            top = 470 if ri == 0 else 640 + (ri - 1) * 300 + R + 70
            c.set_source_rgba(*rgb(CREAM, .5)); c.set_line_width(2); c.move_to(x, top); c.line_to(x, y - R - 16); c.stroke()
            c.set_source_rgba(*rgb(GOLD)); c.rectangle(x - 16, y - R - 18, 32, 20); c.fill()
            c.set_source_rgba(*rgb(VOLT)); c.arc(x, y, R + 7, 0, 2 * math.pi); c.fill()
            slots.append((x, y, p))
    im.alpha_composite(to_pil(s))
    for x, y, (h, nm, ph) in slots:
        if ph:
            a = ImageOps.fit(Image.open(ph).convert("RGB"), (2 * R, 2 * R), centering=(.55, .45))
        else:
            a = Image.new("RGB", (2 * R, 2 * R), PAL[sport]["mid"]); ad = ImageDraw.Draw(a)
            ad.text((R, R), initials(nm), font=f("InterDisplay-Black.otf", 70), fill=CREAM, anchor="mm")
        m = Image.new("L", (2 * R, 2 * R), 0); ImageDraw.Draw(m).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
        im.paste(a, (int(x - R), int(y - R)), m)
    im = im.convert("RGB"); d = ImageDraw.Draw(im)
    d.text((80, 250), "FROM BEYOND100" if sport == "tennis" else "FROM BEYOND PADEL", font=f("Inter-ExtraBold.otf", 30), fill=VOLT)
    hs = 140
    while d.textlength("Happy holidays.", font=f("InterDisplay-Black.otf", hs)) > W - 160: hs -= 4
    d.text((76, 290 + (140 - hs) // 2), "Happy holidays.", font=f("InterDisplay-Black.otf", hs), fill=CREAM)
    for x, y, (h, nm, ph) in slots:
        fs = 24
        while d.textlength(h, font=f("Inter-Bold.otf", fs)) > 300 and fs > 16: fs -= 1
        d.text((x, y + R + 22), h, font=f("Inter-Bold.otf", fs), fill=CREAM, anchor="mt")
    d.text((80, 1190), "See you in 2027.", font=f("InterDisplay-Black.otf", 64), fill=VOLT)
    d.text((W - 80, 1220), P["follow"], font=f("Inter-SemiBold.otf", 26), fill=CREAM, anchor="rm")
    im.save(out, quality=93)


if __name__ == "__main__":
    X = "/tmp/xmas/"
    cover("tennis", X + "v2t1.jpg")
    player("tennis", X + "wf.jpg", "Weronika", "Falkowska", "@weronika.falkowska", "Photo: @weronika.falkowska / @mpiecha", 1, 4, X + "v2t2.jpg")
    closing("tennis", [("@weronika.falkowska", "Weronika Falkowska", X + "wf.jpg"), ("@mees_rottgering", "Mees Röttgering", None),
                       ("@matisse.bobichon", "Matisse Bobichon", None), ("@jojogarland", "Joanna Garland", None), ("@knoxchallenger", "Knoxville Challenger", None)], X + "v2t3.jpg")
    cover("padel", X + "v2p1.jpg")
    player("padel", X + "jb.jpg", "Julieta", "Bidahorria", "@julybidahorria", "Photo: @julybidahorria", 1, 6, X + "v2p2.jpg")
    closing("padel", [("@julybidahorria", "Julieta Bidahorria", X + "jb.jpg"), ("@miguel.deus", "Miguel Deus", None), ("@martatalavan", "Marta Talavan", None),
                      ("@virginiariera", "Virginia Riera", None), ("@jimenavelascoo_", "Jimena Velasco", None), ("@patiribeiropadel", "Patricia Ribeiro", None)], X + "v2p3.jpg")
    ims = [Image.open(X + k + ".jpg") for k in ("v2t1", "v2t2", "v2t3", "v2p1", "v2p2", "v2p3")]
    sh = Image.new("RGB", (3 * 540 + 40, 2 * 675 + 30), (240, 240, 240))
    for i, x in enumerate(ims): sh.paste(x.resize((540, 675)), (10 + (i % 3) * 550, 10 + (i // 3) * 685))
    sh.save("/home/claude/natal-maqueta-v2.jpg", quality=90); print("ok")
