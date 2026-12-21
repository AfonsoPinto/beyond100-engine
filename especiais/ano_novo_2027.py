"""Especial de Ano Novo 2027 — "Wishlist 2027". Fogo de artifício e confettis a cairo, fotos reais licenciadas/autorizadas."""
import math, random, sys
sys.path.insert(0, "/tmp/xmas"); sys.path.insert(0, __import__("os").path.dirname(__file__))
import make2 as M
import cairocffi as cairo
from PIL import Image, ImageDraw

W, H, f, rgb, VOLT, CREAM, GOLD = M.W, M.H, M.f, M.rgb, M.VOLT, M.CREAM, M.GOLD
PAL = M.PAL


def firework(c, x, y, R, col, rays=22, seed=0):
    r = random.Random(seed)
    g = cairo.RadialGradient(x, y, 0, x, y, R * 1.3); g.add_color_stop_rgba(0, *rgb(col, .35)); g.add_color_stop_rgba(1, *rgb(col, 0))
    c.set_source(g); c.arc(x, y, R * 1.3, 0, 2 * math.pi); c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(rays):
        a = 2 * math.pi * k / rays + r.uniform(-.05, .05); r0, r1 = R * r.uniform(.18, .3), R * r.uniform(.78, 1.0)
        c.set_source_rgba(*rgb(col, .9)); c.set_line_width(r.uniform(2.5, 4.5))
        c.move_to(x + r0 * math.cos(a), y + r0 * math.sin(a)); c.line_to(x + r1 * math.cos(a), y + r1 * math.sin(a)); c.stroke()
        c.set_source_rgba(*rgb(CREAM, .95)); c.arc(x + (r1 + 8) * math.cos(a), y + (r1 + 8) * math.sin(a), 3.2, 0, 2 * math.pi); c.fill()


def confetti(c, n, seed, y0=0, y1=H, a=.85):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.uniform(0, W), r.uniform(y0, y1); col = r.choice([VOLT, GOLD, CREAM]); w, h = r.uniform(8, 16), r.uniform(4, 7)
        c.save(); c.translate(x, y); c.rotate(r.uniform(0, math.pi)); c.set_source_rgba(*rgb(col, a * r.uniform(.6, 1)))
        c.rectangle(-w / 2, -h / 2, w, h); c.fill(); c.restore()


def cover(sport, out):
    P = PAL[sport]; im = M.bg(sport, 31); s, c = M.layer()
    firework(c, 820, 330, 170, VOLT, 24, 1); firework(c, 600, 170, 95, GOLD, 18, 2); firework(c, 960, 640, 80, CREAM, 16, 3)
    confetti(c, 90, 7)
    im.alpha_composite(M.to_pil(s)); im = im.convert("RGB"); d = ImageDraw.Draw(im)
    d.text((80, 110), P["brand"], font=f("Inter-ExtraBold.otf", 30), fill=VOLT)
    d.text((80, 150), "HAPPY NEW YEAR", font=f("Inter-SemiBold.otf", 26), fill=CREAM)
    d.text((70, 560), "2027", font=f("InterDisplay-Black.otf", 290), fill=VOLT)
    d.text((80, 860), "WISHLIST", font=f("InterDisplay-Black.otf", 120), fill=CREAM)
    sub = ["The names we think break", "into the top 100 this year."] if sport == "tennis" else ["The names we think climb", "into the top 20 this year."]
    for i, ln in enumerate(sub): d.text((84, 1010 + i * 50), ln, font=f("Inter-SemiBold.otf", 38), fill=CREAM)
    d.rounded_rectangle([80, 1180, 300, 1248], radius=34, fill=VOLT)
    d.text((190, 1214), "SWIPE  →", font=f("Inter-ExtraBold.otf", 26), fill=P["bg"], anchor="mm")
    d.text((W - 80, 1214), P["follow"], font=f("Inter-SemiBold.otf", 26), fill=CREAM, anchor="rm")
    im.save(out, quality=93)


def player(sport, photo, first, last, handle, credit, rank, goal, meta, out):
    P = PAL[sport]; im = M.fit_photo(photo); s, c = M.layer()
    g = cairo.LinearGradient(0, H * .45, 0, H); g.add_color_stop_rgba(0, *rgb(P["bg"], 0)); g.add_color_stop_rgba(.5, *rgb(P["bg"], .82)); g.add_color_stop_rgba(1, *rgb(P["bg"], .98))
    c.set_source(g); c.paint()
    g2 = cairo.LinearGradient(0, 0, 0, 300); g2.add_color_stop_rgba(0, *rgb(P["bg"], .7)); g2.add_color_stop_rgba(1, *rgb(P["bg"], 0)); c.set_source(g2); c.rectangle(0, 0, W, 300); c.fill()
    confetti(c, 26, hash(last) % 97, 0, 320, .9)
    im.alpha_composite(M.to_pil(s)); im = im.convert("RGB"); d = ImageDraw.Draw(im)
    # bilhete "2027" (rank de hoje → objetivo)
    x0, y0 = 80, 110; d.rounded_rectangle([x0, y0, x0 + 560, y0 + 112], radius=18, fill=VOLT)
    d.line([x0 + 150, y0 + 14, x0 + 150, y0 + 98], fill=P["bg"], width=3)
    d.text((x0 + 75, y0 + 30), "2027", font=f("InterDisplay-Black.otf", 40), fill=P["bg"], anchor="mt")
    d.text((x0 + 75, y0 + 74), "WISHLIST", font=f("Inter-ExtraBold.otf", 17), fill=P["bg"], anchor="mt")
    d.text((x0 + 172, y0 + 18), "NOW", font=f("Inter-ExtraBold.otf", 18), fill=P["bg"])
    d.text((x0 + 172, y0 + 42), f"#{rank}", font=f("InterDisplay-Black.otf", 48), fill=P["bg"])
    d.text((x0 + 330, y0 + 18), "TARGET", font=f("Inter-ExtraBold.otf", 18), fill=P["bg"])
    d.text((x0 + 330, y0 + 42), goal, font=f("InterDisplay-Black.otf", 48), fill=P["bg"])
    d.text((80, 900), first.upper(), font=f("InterDisplay-Black.otf", 62), fill=VOLT)
    sz = 156
    while d.textlength(last.upper(), font=f("InterDisplay-Black.otf", sz)) > W - 160: sz -= 4
    d.text((76, 963), last.upper(), font=f("InterDisplay-Black.otf", sz), fill=CREAM)
    d.text((82, 963 + sz + 24), meta, font=f("Inter-SemiBold.otf", 34), fill=CREAM)
    d.text((80, 1272), handle, font=f("Inter-SemiBold.otf", 26), fill=VOLT)
    d.text((W - 80, 1272), credit, font=f("Inter-Medium.otf", 22), fill=CREAM, anchor="ra")
    im.save(out, quality=93)


def closing(sport, out):
    P = PAL[sport]; im = M.bg(sport, 41); s, c = M.layer()
    firework(c, 260, 300, 120, GOLD, 20, 5); firework(c, 820, 240, 150, VOLT, 24, 6); confetti(c, 80, 9)
    im.alpha_composite(M.to_pil(s)); im = im.convert("RGB"); d = ImageDraw.Draw(im)
    d.text((80, 620), "WHO'S ON", font=f("Inter-ExtraBold.otf", 34), fill=VOLT)
    d.text((76, 665), "your list?", font=f("InterDisplay-Black.otf", 150), fill=CREAM)
    d.text((82, 870), "Tell us in the comments 👇".replace(" 👇", "."), font=f("Inter-SemiBold.otf", 40), fill=CREAM)
    d.text((80, 1150), "Happy New Year.", font=f("InterDisplay-Black.otf", 72), fill=VOLT)
    d.text((80, 1250), P["follow"], font=f("Inter-SemiBold.otf", 28), fill=CREAM)
    im.save(out, quality=93)


if __name__ == "__main__":
    X = "/tmp/ny/"
    cover("tennis", X + "t1.jpg")
    player("tennis", X + "moise-kouame.jpg", "Moïse", "Kouamé", "@moisekouame09", "Photo: Hameltion / CC BY-SA 4.0", 135, "TOP 100", "17 years old · France", X + "t2.jpg")
    player("tennis", X + "laura-samson.jpg", "Laura", "Samson", "@samsonlauraa", "Photo: Hameltion / CC BY-SA 4.0", 115, "TOP 100", "18 years old · Czechia", X + "t3.jpg")
    closing("tennis", X + "t4.jpg")
    cover("padel", X + "p1.jpg"); closing("padel", X + "p4.jpg")
    ims = [Image.open(X + k + ".jpg") for k in ("t1", "t2", "t3", "t4", "p1", "p4")]
    sh = Image.new("RGB", (4 * 420 + 10, 2 * 535 + 10), (240, 240, 240))
    for i, x in enumerate(ims): sh.paste(x.resize((405, 506)), (10 + (i % 4) * 420, 10 + (i // 4) * 535))
    sh.save("/home/claude/ano-novo-maqueta.jpg", quality=90); print("ok")
