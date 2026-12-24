"""Cartão Top 10 (14/12/2026, aprovado pelo Afonso): fundo contínuo, foto grande, uma só tipografia (Inter), nomes e pontos grandes.

render(d, out, theme="padel"|"tennis"); d = {photo, tags[], subtitle, rows[{left,name,points,hot,move}], foot, credit}"""
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1350
import os
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + os.sep
THEMES = {
    "padel": {"top": (16, 58, 92), "bottom": (5, 22, 38), "ink": (8, 34, 58), "soft": (169, 192, 214), "line": (36, 80, 122),
              "brand": "BEYOND PADEL", "follow": "Follow @beyond100.padel"},
    "tennis": {"top": (17, 66, 51), "bottom": (6, 28, 21), "ink": (9, 40, 31), "soft": (176, 196, 183), "line": (44, 93, 76),
               "brand": "BEYOND100", "follow": "Follow @beyond100.tennis"},
}
CREAM, VOLT = (247, 242, 230), (217, 242, 61)


def _layout(novo):
    """24/12/2026: layout "foto inteira" (foto_cards.py); LAYOUT=antigo volta ao desenho desta função."""
    def deco(antigo):
        def f(*a, **k):
            import foto_cards
            return foto_cards.liga(novo)(antigo)(*a, **k)
        f.__name__, f.__doc__ = antigo.__name__, antigo.__doc__
        return f
    return deco


def F(name, size):
    return ImageFont.truetype(FONTS + name, size)


@_layout("top10")
def render(d, out, theme="padel"):
    T = THEMES[theme]
    img = Image.new("RGB", (W, H))
    g = ImageDraw.Draw(img)
    for y in range(H):                                              # um só degradê, sem quebras
        t = y / (H - 1)
        g.line([(0, y), (W, y)], fill=tuple(int(T["top"][i] + (T["bottom"][i] - T["top"][i]) * t) for i in range(3)))
    # foto grande no topo, fundida com o fundo
    HERO = 640
    with Image.open(d["photo"]) as im:
        ph = ImageOps.fit(im.convert("RGB"), (W, HERO), Image.LANCZOS, centering=(0.5, 0.0))
    mask = Image.new("L", (W, HERO), 255)
    md = ImageDraw.Draw(mask)
    for y in range(HERO):
        a = 255 if y < 300 else int(255 * max(0.0, 1 - (y - 300) / (HERO - 300)) ** 1.4)
        md.line([(0, y), (W, y)], fill=a)
    img.paste(ph, (0, 0), mask)
    # escurece a esquerda para o texto ler bem
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for x in range(W):
        a = 150 * max(0.0, 1 - x / 700)
        for y in range(0, HERO, 4):
            od.line([(x, y), (x, y + 3)], fill=T["bottom"] + (int(a * max(0.0, 1 - max(0, y - 300) / (HERO - 300))),))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    dr = ImageDraw.Draw(img)

    # marca + etiquetas
    fb = F("Inter-ExtraBold.otf", 28)
    tw = dr.textlength(T["brand"], font=fb) + 8 * (len(T["brand"]) - 1)
    dr.rounded_rectangle([60, 50, 60 + tw + 56, 112], radius=31, fill=CREAM)
    x = 60 + 28
    for c in T["brand"]:
        dr.text((x, 81), c, font=fb, fill=T["ink"], anchor="lm")
        x += dr.textlength(c, font=fb) + 8
    x = 60
    for i, lab in enumerate(d["tags"]):
        ft = F("Inter-ExtraBold.otf", 26)
        w_ = dr.textlength(lab, font=ft) + 40
        dr.rounded_rectangle([x, 132, x + w_, 180], radius=24, fill=VOLT if i == 0 else CREAM)
        dr.text((x + w_ / 2, 156), lab, font=ft, fill=T["ink"], anchor="mm")
        x += w_ + 12

    # título
    dr.text((60, 508), "TOP 10", font=F("InterDisplay-Black.otf", 168), fill=CREAM, anchor="ls")
    sub = d["subtitle"].upper()
    fs = F("Inter-ExtraBold.otf", 40)
    while dr.textlength(sub, font=fs) > W - 120:
        fs = F("Inter-ExtraBold.otf", fs.size - 2)
    dr.text((60, 568), sub, font=fs, fill=VOLT, anchor="ls")

    # lista
    y0, pitch = 604, 60
    rows = d["rows"]
    prev = None
    for i, r in enumerate(rows):
        y = y0 + i * pitch
        hot = r.get("hot")
        if hot:
            dr.rounded_rectangle([40, y, W - 40, y + pitch - 6], radius=18, fill=VOLT)
        elif i:
            dr.line([(60, y - 3), (W - 60, y - 3)], fill=T["line"], width=1)
        ink = T["ink"] if hot else CREAM
        cy = y + (pitch - 6) / 2
        dr.text((84, cy), str(r["left"]), font=F("InterDisplay-Black.otf", 38), fill=T["ink"] if hot else VOLT, anchor="lm")
        dr.text((160, cy), r["name"], font=F("InterDisplay-Bold.otf", 40), fill=ink, anchor="lm")
        pts = r["points"]
        fp = F("Inter-SemiBold.otf", 34)
        dr.text((W - 84, cy), pts, font=fp, fill=T["ink"] if hot else T["soft"], anchor="rm")
        if hot and r.get("move"):                                    # seta desenhada (não depende da fonte)
            xr = W - 84 - dr.textlength(pts, font=fp) - 44
            fm = F("Inter-ExtraBold.otf", 28)
            mv = str(r["move"])
            dr.text((xr, cy), mv, font=fm, fill=T["ink"], anchor="rm")
            tx = xr - dr.textlength(mv, font=fm) - 14
            dr.polygon([(tx - 10, cy + 8), (tx + 10, cy + 8), (tx, cy - 10)], fill=T["ink"])

    dr.text((W / 2, 1262), d["foot"], font=F("Inter-Medium.otf", 26), fill=T["soft"], anchor="mm")
    dr.text((W / 2, 1306), T["follow"], font=F("InterDisplay-Bold.otf", 34), fill=CREAM, anchor="mm")
    fc = F("Inter-Medium.otf", 17)
    dr.text((W - 40, 1336), d["credit"], font=fc, fill=T["soft"], anchor="rm")
    img.save(out, quality=95)
