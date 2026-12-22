"""Ano Novo 2027 v3 — "The 2027 Wishlist", editorial: capa com as fotos reais DENTRO dos números 2027, slides com
a subida até ao objetivo (barra de progresso), fecho em mosaico. Sem fogo de artifício."""
import sys
sys.path.insert(0, "/tmp/xmas")
import make2 as M
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageOps, ImageFilter

W, H, f, rgb, VOLT, CREAM = M.W, M.H, M.f, M.rgb, M.VOLT, M.CREAM
PAL = M.PAL
GOLD = (233, 205, 140)


def collage(photos, w, h, cols):
    rows = (len(photos) + cols - 1) // cols; cw, ch = w // cols + 1, h // rows + 1
    im = Image.new("RGB", (w, h))
    for i, p in enumerate(photos):
        t = ImageOps.fit(Image.open(p).convert("RGB"), (cw, ch), centering=(.5, .35))
        im.paste(t, ((i % cols) * (w // cols), (i // cols) * (h // rows)))
    return im


def cover(sport, photos, n_names, out):
    P = PAL[sport]; im = Image.new("RGB", (W, H), P["bg"]); d = ImageDraw.Draw(im)
    m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m); bs = 700
    while md.textlength("20", font=f("InterDisplay-Black.otf", bs)) > W - 110: bs -= 10
    while True:
        big = f("InterDisplay-Black.otf", bs); m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m)
        md.text((W // 2, 180), "20", font=big, fill=255, anchor="mt"); b1 = m.getbbox()
        md.text((W // 2, b1[3] + 20), "27", font=big, fill=255, anchor="mt")
        if m.getbbox()[3] <= 1085 or bs < 300: break
        bs -= 10
    col = collage(photos, W, H, 3)
    col = Image.blend(col, Image.new("RGB", (W, H), P["bg"]), .12)
    im.paste(col, (0, 0), m)
    edge = m.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
    im.paste(Image.new("RGB", (W, H), VOLT), (0, 0), edge)
    d = ImageDraw.Draw(im)
    d.text((80, 96), P["brand"], font=f("Inter-ExtraBold.otf", 30), fill=VOLT)
    d.text((W - 80, 96), "HAPPY NEW YEAR", font=f("Inter-ExtraBold.otf", 30), fill=CREAM, anchor="ra")
    d.line([80, 150, W - 80, 150], fill=(*CREAM,), width=2)
    d.text((80, 1120), "THE 2027 WISHLIST", font=f("InterDisplay-Black.otf", 76), fill=CREAM)
    sub = f"{n_names} names we think break into the top 100." if sport == "tennis" else f"{n_names} names we think climb into the top 20."
    d.text((82, 1222), sub, font=f("Inter-SemiBold.otf", 32), fill=VOLT)
    d.text((W - 80, 1280), "SWIPE →", font=f("Inter-ExtraBold.otf", 24), fill=CREAM, anchor="rm")
    im.save(out, quality=93)


def player(sport, photo, first, last, handle, credit, rank, target, meta, out):
    """target: número do objetivo (100 ténis, 20 padel)."""
    P = PAL[sport]; im = M.fit_photo(photo); s, c = M.layer()
    g = cairo.LinearGradient(0, H * .40, 0, H); g.add_color_stop_rgba(0, *rgb(P["bg"], 0)); g.add_color_stop_rgba(.5, *rgb(P["bg"], .86)); g.add_color_stop_rgba(1, *rgb(P["bg"], .99))
    c.set_source(g); c.paint()
    g2 = cairo.LinearGradient(0, 0, 0, 240); g2.add_color_stop_rgba(0, *rgb(P["bg"], .75)); g2.add_color_stop_rgba(1, *rgb(P["bg"], 0)); c.set_source(g2); c.rectangle(0, 0, W, 240); c.fill()
    im.alpha_composite(M.to_pil(s)); d = ImageDraw.Draw(im)
    d.text((80, 96), "THE 2027 WISHLIST", font=f("Inter-ExtraBold.otf", 28), fill=VOLT)
    d.text((W - 80, 96), PAL[sport]["brand"], font=f("Inter-ExtraBold.otf", 28), fill=CREAM, anchor="ra")
    d.text((80, 760), first.upper(), font=f("InterDisplay-Black.otf", 58), fill=VOLT)
    sz = 150
    while d.textlength(last.upper(), font=f("InterDisplay-Black.otf", sz)) > W - 160: sz -= 4
    d.text((76, 818), last.upper(), font=f("InterDisplay-Black.otf", sz), fill=CREAM)
    d.text((82, 818 + sz + 16), meta, font=f("Inter-SemiBold.otf", 32), fill=CREAM)
    # a subida: hoje → objetivo
    y = 1070; x0, x1 = 80, W - 80
    d.text((x0, y), "NOW", font=f("Inter-ExtraBold.otf", 20), fill=CREAM)
    d.text((x1, y), "2027 TARGET", font=f("Inter-ExtraBold.otf", 20), fill=VOLT, anchor="ra")
    d.text((x0, y + 26), f"#{rank}", font=f("InterDisplay-Black.otf", 64), fill=CREAM)
    d.text((x1, y + 26), f"TOP {target}", font=f("InterDisplay-Black.otf", 64), fill=VOLT, anchor="ra")
    by = y + 118; d.rounded_rectangle([x0, by, x1, by + 12], radius=6, fill=(*[int(v * .45) for v in CREAM],))
    frac = max(.08, min(.92, target / rank)); xm = x0 + (x1 - x0) * frac
    d.rounded_rectangle([x0, by, xm, by + 12], radius=6, fill=VOLT); d.ellipse([xm - 14, by - 8, xm + 14, by + 20], fill=VOLT)
    d.text((xm, by + 30), f"{rank - target} spots to go", font=f("Inter-SemiBold.otf", 22), fill=CREAM, anchor="ma")
    d.text((80, 1272), handle, font=f("Inter-SemiBold.otf", 26), fill=VOLT)
    d.text((W - 80, 1272), credit, font=f("Inter-Medium.otf", 22), fill=CREAM, anchor="ra")
    im.convert("RGB").save(out, quality=93)


def closing(sport, photos, out):
    P = PAL[sport]; col = collage(photos, W, H, 3)
    im = Image.blend(col, Image.new("RGB", (W, H), P["bg"]), .72); d = ImageDraw.Draw(im)
    d.rounded_rectangle([80, 430, W - 80, 920], radius=30, fill=P["bg"])
    d.text((130, 480), "WHO'S ON", font=f("Inter-ExtraBold.otf", 34), fill=VOLT)
    d.text((126, 522), "your list?", font=f("InterDisplay-Black.otf", 150), fill=CREAM)
    d.text((132, 720), "Tell us in the comments.", font=f("Inter-SemiBold.otf", 40), fill=CREAM)
    d.text((132, 800), "Happy New Year from " + ("Beyond100." if sport == "tennis" else "Beyond Padel."), font=f("Inter-SemiBold.otf", 32), fill=VOLT)
    d.text((80, 1272), P["follow"], font=f("Inter-SemiBold.otf", 26), fill=CREAM)
    im.save(out, quality=93)


if __name__ == "__main__":
    X = "/tmp/ny/"
    ph = [X + s + ".jpg" for s in ("moise-kouame", "laura-samson", "federico-cina", "teodora-kostovic", "rei-sakamoto", "alexandra-shubladze", "nishesh-basavareddy", "moise-kouame", "laura-samson")]
    cover("tennis", ph, 7, X + "v3t1.jpg")
    player("tennis", X + "moise-kouame.jpg", "Moïse", "Kouamé", "@moisekouame09", "Photo: Hameltion / CC BY-SA 4.0", 135, 100, "17 years old · France", X + "v3t2.jpg")
    player("tennis", X + "laura-samson.jpg", "Laura", "Samson", "@samsonlauraa", "Photo: Hameltion / CC BY-SA 4.0", 115, 100, "18 years old · Czechia", X + "v3t3.jpg")
    closing("tennis", ph, X + "v3t4.jpg")
    ims = [Image.open(X + k + ".jpg") for k in ("v3t1", "v3t2", "v3t3", "v3t4")]
    sh = Image.new("RGB", (4 * 420 + 10, 535 + 10), (240, 240, 240))
    for i, x in enumerate(ims): sh.paste(x.resize((405, 506)), (10 + i * 420, 10))
    sh.save("/home/claude/ano-novo-maqueta-v3.jpg", quality=90); print("ok")
