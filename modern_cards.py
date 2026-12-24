"""Cartões de resultado "modernos" (proposta de 9/11/2026), iguais para ténis e padel (só mudam as cores).
  A "scorebug"  : foto a toda a altura, nome enorme em baixo e o resultado em colunas, como os grafismos de TV
  B "poster"    : foto em cima com corte inclinado, apelido gigante condensado e os sets em números grandes
  C "app"       : foto a toda a altura e um placar flutuante (vidro escuro) com os dois lados, como numa app de resultados
d = {sport, kicker, level, tournament, round, date, winners:[{name, short, country, rank}], losers:[...], sets:[(w,l)],
     photo, credit, line (frase curta, opcional), handle (opcional)}
Sem foto boa não há cartão (regra do Afonso, 9/11/2026)."""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1350
# 16/11/2026: a grelha do perfil do Instagram mostra 3:4 (corta ~34 px de cada lado de um post 4:5); texto e caixas ficam dentro desta margem
MX, BX = 88, 64
INTER = "/usr/share/fonts/opentype/inter/"
PALETTE = {"tennis": {"bg": (8, 34, 26), "mid": (14, 58, 45), "acc": (217, 242, 61), "cream": (247, 242, 230), "soft": (176, 196, 183),
                      "brand": "BEYOND100", "follow": "@beyond100.tennis"},
           "padel": {"bg": (6, 26, 44), "mid": (12, 46, 74), "acc": (217, 242, 61), "cream": (247, 242, 230), "soft": (169, 192, 214),
                     "brand": "BEYOND PADEL", "follow": "@beyond100.padel"}}


def _layout(novo):
    """24/12/2026: três layouts à vez (foto_cards.py); LAYOUT=antigo volta ao desenho desta função."""
    def deco(antigo):
        def f(*a, **k):
            import foto_cards
            return foto_cards.liga(novo)(antigo)(*a, **k)
        f.__name__, f.__doc__ = antigo.__name__, antigo.__doc__
        return f
    return deco


def F(weight, size):
    names = {"black": ["InterDisplay-Black.otf", "Inter-Black.otf"], "xb": ["InterDisplay-ExtraBold.otf", "Inter-ExtraBold.otf"],
             "bold": ["InterDisplay-Bold.otf", "Inter-Bold.otf"], "semi": ["InterDisplay-SemiBold.otf", "Inter-SemiBold.otf"],
             "med": ["InterDisplay-Medium.otf", "Inter-Medium.otf"]}[weight]
    for d in (INTER, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + "/", "/usr/share/fonts/truetype/inter/"):
        for n in names:
            if os.path.exists(d + n):
                return ImageFont.truetype(d + n, size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def _fit(d, text, weight, size, maxw, minsize=20):
    while size > minsize and d.textlength(text, font=F(weight, size)) > maxw:
        size -= 2
    return F(weight, size)


def _squeeze(text, weight, size, color, sx=0.78, track=-2):
    """Texto condensado (Inter Black comprimido na horizontal): imagem RGBA recortada."""
    f = F(weight, size)
    tmp = Image.new("RGBA", (int(len(text) * size * 1.1) + 40, int(size * 1.4)), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    x = 0
    for ch in text:
        d.text((x, 0), ch, font=f, fill=color)
        x += d.textlength(ch, font=f) + track
    bb = tmp.getbbox() or (0, 0, 1, 1)
    tmp = tmp.crop(bb)
    return tmp.resize((max(1, int(tmp.width * sx)), tmp.height), Image.LANCZOS)


def _paste_sq(img, text, weight, size, color, x, y, maxw, sx=0.78, anchor="lt"):
    t = _squeeze(text, weight, size, color, sx)
    if t.width > maxw:
        t = t.resize((maxw, max(1, int(t.height * maxw / t.width))), Image.LANCZOS)
    if anchor == "lb":
        y -= t.height
    elif anchor == "rb":
        x -= t.width
        y -= t.height
    img.paste(t, (int(x), int(y)), t)
    return t.width, t.height


def _photo(fp, size, centering=(0.5, 0.22)):
    return ImageOps.fit(Image.open(fp).convert("RGB"), size, Image.LANCZOS, centering=centering).convert("RGBA")


def _grad(img, y0, y1, color, a0, a1):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(y0, y1):
        a = int(a0 + (a1 - a0) * (y - y0) / max(1, y1 - y0))
        d.line([(0, y), (img.width, y)], fill=color + (a,))
    return Image.alpha_composite(img, ov)


def _chips(d, x, y, labels, P, size=24):
    for i, lab in enumerate([l for l in labels if l]):
        f = F("bold", size)
        tw = d.textlength(lab, font=f) + 30
        fill, fg = (P["acc"], P["bg"]) if i == 0 else (P["cream"], P["bg"])
        d.rounded_rectangle([x, y, x + tw, y + size + 22], radius=(size + 22) // 2, fill=fill)
        d.text((x + tw / 2, y + (size + 22) / 2), lab, font=f, fill=fg, anchor="mm")
        x += tw + 10


def _side(ps, short=False):
    if len(ps) == 1:
        return ps[0]["name"]
    return " / ".join((p.get("short") or p["name"].split()[-1]) for p in ps)


def _meta(ps):
    return "  ·  ".join(" ".join(x for x in [p.get("country") or "", f"#{p['rank']}" if p.get("rank") else ""] if x) for p in ps)


def _footer(img, d, P, credit):
    d.text((MX, H - 46), P["follow"], font=F("semi", 24), fill=P["cream"], anchor="ls")
    credit = " ".join((credit or "").split())         # 21/11/2026: créditos da Commons podem trazer quebras de linha
    if credit:
        d.text((W - MX, H - 46), credit, font=_fit(d, credit, "med", 18, 560, 12), fill=P["soft"], anchor="rs")


# ------------------------------------------------------------------ A: scorebug
@_layout("result_a")
def card_a(d_, out):
    P = PALETTE[d_.get("sport", "tennis")]
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    img.alpha_composite(_photo(d_["photo"], (W, H)))
    img = _grad(img, 0, 260, (0, 0, 0), 150, 0)
    img = _grad(img, 640, H, P["bg"], 0, 250).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, [d_.get("kicker"), d_.get("level")], P)
    if d_.get("loser_photo"):                                        # surpresa: quem caiu, a preto e branco
        s = 250
        lp = ImageOps.grayscale(Image.open(d_["loser_photo"]).convert("RGB")).convert("RGB")
        lp = ImageOps.fit(lp, (s, s), Image.LANCZOS, centering=(0.5, 0.2))
        mk = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mk).ellipse([0, 0, s - 1, s - 1], fill=255)
        cx, cy = W - MX - s, 230
        d.ellipse([cx - 8, cy - 8, cx + s + 8, cy + s + 8], fill=(226, 66, 52))
        img.paste(lp, (cx, cy), mk)
        d = ImageDraw.Draw(img, "RGBA")
        lab = "KNOCKED OUT"
        d.text((cx + s / 2, cy + s + 44), lab, font=F("black", 24), fill=P["cream"], anchor="ms")
        lr = d_["losers"][0]
        t = lr["name"] + (f"  #{lr['rank']}" if lr.get("rank") else "")
        d.text((cx + s / 2, cy + s + 78), t, font=_fit(d, t, "semi", 24, s + 60), fill=P["soft"], anchor="ms")
    if d_.get("line"):
        d.text((MX, 790), d_["line"].upper(), font=_fit(d, d_["line"].upper(), "bold", 30, W - 2 * MX), fill=P["acc"], anchor="ls")
    wname = _side(d_["winners"]).upper()
    _paste_sq(img, wname, "black", 150, P["cream"] + (255,), MX, 960, W - 2 * MX, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, 1000), _meta(d_["winners"]), font=F("semi", 26), fill=P["soft"], anchor="ls")
    # tabela de sets (estilo TV)
    y0, rows = 1050, [(d_["winners"], True), (d_["losers"], False)]
    n = len(d_["sets"])
    cw = 74
    x_sets = W - MX - n * cw
    for k, (ps, win) in enumerate(rows):
        y = y0 + k * 82
        d.rounded_rectangle([MX, y, W - MX, y + 72], radius=18, fill=(255, 255, 255, 34) if win else (0, 0, 0, 90))
        nm = _side(ps)
        d.text((88, y + 48), nm, font=_fit(d, nm, "bold" if win else "semi", 32, x_sets - 120), fill=P["cream"] if win else P["soft"], anchor="ls")
        for i, (a, b) in enumerate(d_["sets"]):
            v, o = (a, b) if win else (b, a)
            cx = x_sets + i * cw + cw / 2
            if v > o:
                d.rounded_rectangle([cx - 30, y + 10, cx + 30, y + 62], radius=12, fill=P["acc"])
            d.text((cx, y + 49), str(v), font=F("black", 36), fill=P["bg"] if v > o else (P["cream"] if win else P["soft"]), anchor="ms")
    sub = " · ".join(x for x in [d_.get("tournament"), d_.get("round"), d_.get("date")] if x).upper()
    d.text((MX, 1236), sub, font=_fit(d, sub, "semi", 24, W - 2 * MX), fill=P["soft"], anchor="ls")
    _footer(img, d, P, d_.get("credit"))
    img.convert("RGB").save(out, quality=94)
    return out


# ------------------------------------------------------------------ B: poster
@_layout("result_b")
def card_b(d_, out):
    P = PALETTE[d_.get("sport", "tennis")]
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    ph = _photo(d_["photo"], (W, 900))
    m = Image.new("L", (W, 900), 255)
    ImageDraw.Draw(m).polygon([(0, 900), (W, 760), (W, 900)], fill=0)       # corte inclinado em baixo
    img.paste(ph, (0, 0), m)
    img = _grad(img, 0, 240, (0, 0, 0), 140, 0)
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(0, 902), (W, 762), (W, 776), (0, 916)], fill=P["acc"])
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, [d_.get("kicker"), d_.get("level")], P)
    w = d_["winners"]
    last = (w[0].get("short") or w[0]["name"].split()[-1]).upper() if len(w) == 1 else _side(w).upper()
    first = w[0]["name"].split()[0].upper() if len(w) == 1 else ""
    if first:
        d.text((62, 700), first, font=F("bold", 40), fill=P["cream"], anchor="ls")
    img = _grad(img, 560, 900, (0, 0, 0), 0, 120).convert("RGB")
    _paste_sq(img, last, "black", 210, P["cream"] + (255,), MX, 890, W - 2 * MX, sx=0.72, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    # sets em números grandes
    x = MX
    for a, b in d_["sets"]:
        s = f"{a}-{b}"
        f = F("black", 92)
        d.text((x, 1060), s, font=f, fill=P["acc"] if a > b else P["soft"], anchor="ls")
        x += d.textlength(s, font=f) + 40
    los = "def. " + _side(d_["losers"]) + ("  " + _meta(d_["losers"]) if _meta(d_["losers"]) else "")
    d.text((MX, 1120), los, font=_fit(d, los, "semi", 30, W - 2 * MX), fill=P["cream"], anchor="ls")
    sub = " · ".join(x for x in [d_.get("tournament"), d_.get("round"), d_.get("date")] if x).upper()
    d.text((MX, 1172), sub, font=_fit(d, sub, "semi", 24, W - 2 * MX), fill=P["soft"], anchor="ls")
    road = [x for x in (d_.get("road") or []) if x[0] != "F"][-5:]
    if road:                                                          # campeão: o caminho numa linha
        r_ = "  ·  ".join(f"{rd} {n_.split()[-1]}" for rd, n_, _ in road)
        d.text((MX, 1226), "ROAD:  " + r_, font=_fit(d, "ROAD:  " + r_, "semi", 26, W - 2 * MX, 16), fill=P["acc"], anchor="ls")
    elif d_.get("line"):
        d.text((MX, 1226), d_["line"], font=_fit(d, d_["line"], "bold", 30, W - 2 * MX), fill=P["acc"], anchor="ls")
    _footer(img, d, P, d_.get("credit"))
    img.convert("RGB").save(out, quality=94)
    return out


# ------------------------------------------------------------------ C: app
@_layout("result_c")
def card_c(d_, out):
    P = PALETTE[d_.get("sport", "tennis")]
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    img.alpha_composite(_photo(d_["photo"], (W, H)))
    img = _grad(img, 0, 260, (0, 0, 0), 140, 0)
    img = _grad(img, 700, H, (0, 0, 0), 0, 160)
    # placar flutuante em vidro
    box = (BX, 860, W - BX, 1260)
    blur = img.crop(box).filter(ImageFilter.GaussianBlur(28))
    tint = Image.new("RGBA", blur.size, P["bg"] + (190,))
    glass = Image.alpha_composite(blur, tint)
    m = Image.new("L", blur.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, blur.width - 1, blur.height - 1], radius=36, fill=255)
    img.paste(glass, box[:2], m)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle(box, radius=36, outline=(255, 255, 255, 60), width=2)
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, [d_.get("kicker"), d_.get("level")], P)
    big = (d_.get("line") or _side(d_["winners"])).upper()          # sem frase do jogo: os nomes de quem ganhou
    if big:
        _paste_sq(img, big, "black", 96, P["cream"] + (255,), MX, 830, W - 2 * MX, anchor="lb")
        d = ImageDraw.Draw(img, "RGBA")
    x0, y0 = box[0] + 40, box[1] + 40
    sub = " · ".join(x for x in [d_.get("tournament"), d_.get("round")] if x).upper()
    d.text((x0, y0 + 20), sub, font=_fit(d, sub, "bold", 24, 640), fill=P["soft"], anchor="ls")
    d.text((box[2] - 40, y0 + 20), (d_.get("date") or "").upper(), font=F("semi", 22), fill=P["soft"], anchor="rs")
    n = len(d_["sets"])
    cw = 78
    xs = box[2] - 40 - n * cw
    for k, (ps, win) in enumerate([(d_["winners"], True), (d_["losers"], False)]):
        y = y0 + 60 + k * 130
        nm = _side(ps)
        d.text((x0, y + 52), nm, font=_fit(d, nm, "xb" if win else "semi", 44, xs - x0 - 60), fill=P["cream"] if win else P["soft"], anchor="ls")
        d.text((x0, y + 92), _meta(ps), font=F("med", 24), fill=P["soft"], anchor="ls")
        if win:
            d.ellipse([xs - 44, y + 30, xs - 26, y + 48], fill=P["acc"])
        for i, (a, b) in enumerate(d_["sets"]):
            v, o = (a, b) if win else (b, a)
            d.text((xs + i * cw + cw / 2, y + 62), str(v), font=F("black", 60), fill=P["acc"] if v > o else (255, 255, 255, 110), anchor="ms")
    _footer(img, d, P, d_.get("credit"))
    img.convert("RGB").save(out, quality=94)
    return out


# ------------------------------------------------------------------ campeão no mesmo estilo (9/11/2026)
@_layout("champion")
def card_champion(d_, out):
    """d_ = {sport, name, rank, photo, credit, tournament, level, date, final:{opp, opp_rank, sets}, road:[(ronda, nome, rank)]}"""
    P = PALETTE[d_.get("sport", "tennis")]
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    img.alpha_composite(_photo(d_["photo"], (W, H)))
    img = _grad(img, 0, 260, (0, 0, 0), 140, 0)
    img = _grad(img, 600, H, (0, 0, 0), 0, 170)
    road = [x for x in (d_.get("road") or []) if x[0] != "F"][-5:]       # a final já está na linha do resultado
    top = H - 100 - (200 + 50 * len(road))
    box = (BX, top, W - BX, H - 90)
    blur = img.crop(box).filter(ImageFilter.GaussianBlur(28))
    glass = Image.alpha_composite(blur, Image.new("RGBA", blur.size, P["bg"] + (195,)))
    m = Image.new("L", blur.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, blur.width - 1, blur.height - 1], radius=36, fill=255)
    img.paste(glass, box[:2], m)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle(box, radius=36, outline=(255, 255, 255, 60), width=2)
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, ["CHAMPION", d_.get("level")], P)
    nm = d_["name"].split()
    first, last = (" ".join(nm[:-1]), nm[-1]) if len(nm) > 1 else ("", nm[0])
    if first:
        d.text((62, top - 170), first.upper(), font=F("bold", 38), fill=P["cream"], anchor="ls")
    _paste_sq(img, last.upper(), "black", 170, P["cream"] + (255,), MX, top - 24, W - MX - 244, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    if d_.get("rank"):
        d.text((W - MX, top - 34), f"#{d_['rank']}", font=F("black", 64), fill=P["acc"], anchor="rs")
    x0, y0 = box[0] + 40, box[1] + 40
    sub = " · ".join(x for x in [d_.get("tournament"), "Final"] if x).upper()
    d.text((x0, y0 + 20), sub, font=_fit(d, sub, "bold", 24, 640), fill=P["soft"], anchor="ls")
    d.text((box[2] - 40, y0 + 20), (d_.get("date") or "").upper(), font=F("semi", 22), fill=P["soft"], anchor="rs")
    x = x0
    for a, b in d_["final"]["sets"]:
        s = f"{a}-{b}"
        f = F("black", 64)
        d.text((x, y0 + 100), s, font=f, fill=P["acc"] if a > b else P["soft"], anchor="ls")
        x += d.textlength(s, font=f) + 34
    opp = "def. " + (d_["final"].get("opp") or "") + (f"  #{d_['final']['opp_rank']}" if d_["final"].get("opp_rank") else "")
    d.text((x, y0 + 96), opp, font=_fit(d, opp, "semi", 28, box[2] - 40 - x), fill=P["cream"], anchor="ls")
    y = y0 + 150
    for rd, n_, rk in road:
        d.line([(x0, y - 4), (box[2] - 40, y - 4)], fill=(255, 255, 255, 40), width=1)
        d.text((x0, y + 34), rd, font=F("black", 26), fill=P["acc"], anchor="ls")
        d.text((x0 + 80, y + 34), n_, font=_fit(d, n_, "semi", 30, 560), fill=P["cream"], anchor="ls")
        if rk:
            d.text((box[2] - 40, y + 34), f"#{rk}", font=F("semi", 26), fill=P["soft"], anchor="rs")
        y += 50
    _footer(img, d, P, d_.get("credit"))
    img.convert("RGB").save(out, quality=94)
    return out


# ------------------------------------------------------------------ listas semanais (Road, Power Ranking, Climbers), 9/11/2026
def _circle_photo(img, fp, box, ring=None):
    x0, y0, x1, y1 = box
    s = x1 - x0
    ph = ImageOps.fit(Image.open(fp).convert("RGB"), (s, s), Image.LANCZOS, centering=(0.5, 0.2))
    mk = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mk).ellipse([0, 0, s - 1, s - 1], fill=255)
    if ring:
        ImageDraw.Draw(img).ellipse([x0 - 5, y0 - 5, x1 + 5, y1 + 5], fill=ring)
    img.paste(ph, (x0, y0), mk)


def _card_list_single(d_, s, P, out):
    h = s["hero"]
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    ph = _photo(h["photo"], (W, 760), (0.5, 0.2))
    img.alpha_composite(ph, (0, 0))
    img = _grad(img, 0, 260, (0, 0, 0), 150, 0)
    img = _grad(img, 380, 770, P["bg"], 0, 255).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, [d_.get("kicker"), d_.get("date")], P)
    _paste_sq(img, d_["title"].upper(), "black", 118, P["cream"] + (255,), MX, 640, W - 2 * MX, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    if d_.get("sub"):
        d.text((MX, 690), d_["sub"], font=_fit(d, d_["sub"], "semi", 30, W - 2 * MX), fill=P["acc"], anchor="ls")
    nrows = min(6, len(s.get("rows") or []))
    box = (BX, 730, W - BX, min(H - 110, 730 + 26 + 112 + 52 * nrows + 16))
    d.rounded_rectangle(box, radius=34, fill=(0, 0, 0, 70), outline=(255, 255, 255, 50), width=2)
    x0, yy = box[0] + 36, box[1] + 26
    d.text((x0, yy + 40), h.get("big", ""), font=F("black", 36), fill=P["acc"], anchor="ls")
    bx = x0 + d.textlength(h.get("big", ""), font=F("black", 36)) + 20
    d.text((bx, yy + 40), h["name"], font=_fit(d, h["name"], "xb", 40, box[2] - 40 - bx), fill=P["cream"], anchor="ls")
    if h.get("sub"):
        d.text((x0, yy + 80), h["sub"], font=_fit(d, h["sub"], "med", 26, box[2] - 40 - x0), fill=P["soft"], anchor="ls")
    ry = yy + 112
    for left, name, right in s.get("rows", [])[:6]:
        if ry + 40 > box[3] - 10:
            break
        d.line([(x0, ry - 8), (box[2] - 36, ry - 8)], fill=(255, 255, 255, 40), width=1)
        d.text((x0, ry + 28), str(left), font=F("black", 28), fill=P["acc"], anchor="ls")
        nx = x0 + max(70, int(d.textlength(str(left), font=F("black", 28))) + 22)
        d.text((nx, ry + 28), name, font=_fit(d, name, "semi", 30, 480), fill=P["cream"], anchor="ls")
        d.text((box[2] - 36, ry + 28), right, font=_fit(d, right, "semi", 24, 320), fill=P["soft"], anchor="rs")
        ry += 52
    cr = [c for c in d_.get("credits") or [] if c]
    import photo_cards
    _footer(img, d, P, photo_cards.credit_join(*cr) if cr else None)
    img.convert("RGB").save(out, quality=94)
    return out


@_layout("lista_tenis")
def card_list(d_, out):
    """Lista semanal no estilo novo: fundo com a foto do destaque desfocada e escura, título condensado e um painel de vidro
    por secção (destaque com foto + linhas).
    d_ = {sport, kicker, title, sub, foot, sections:[{label, hero:{name, big, sub, move, photo}, rows:[(esq, nome, dir)]}], credits:[...]}"""
    P = PALETTE[d_.get("sport", "tennis")]
    secs = [s for s in d_["sections"] if s.get("hero")][:2]
    bgp = next((s["hero"].get("photo") for s in secs if s["hero"].get("photo")), None)
    if len(secs) == 1 and bgp:                                       # 12/11/2026: uma só secção -> foto grande em cima, lista em baixo
        return _card_list_single(d_, secs[0], P, out)
    img = Image.new("RGBA", (W, H), P["bg"] + (255,))
    if bgp:
        bg = _photo(bgp, (W, H)).filter(ImageFilter.GaussianBlur(26))
        img.alpha_composite(bg)
        img.alpha_composite(Image.new("RGBA", (W, H), P["bg"] + (205,)))
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, 92), P["brand"], font=F("black", 30), fill=P["cream"], anchor="ls")
    _chips(d, MX, 128, [d_.get("kicker"), d_.get("date")], P)
    _paste_sq(img, d_["title"].upper(), "black", 118, P["cream"] + (255,), MX, 330, W - 2 * MX, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    if d_.get("sub"):
        d.text((MX, 380), d_["sub"], font=_fit(d, d_["sub"], "semi", 30, W - 2 * MX), fill=P["acc"], anchor="ls")
    y = 420
    avail = H - 120 - y
    each = (avail - 24 * (len(secs) - 1)) / max(1, len(secs))
    for s in secs:
        box = (BX, int(y), W - BX, int(y + each))
        d.rounded_rectangle(box, radius=34, fill=(0, 0, 0, 70), outline=(255, 255, 255, 50), width=2)
        x0, yy = box[0] + 36, box[1] + 30
        d.text((x0, yy + 22), s.get("label", "").upper(), font=F("bold", 22), fill=P["soft"], anchor="ls")
        h = s["hero"]
        hx = x0
        if h.get("photo"):
            _circle_photo(img, h["photo"], (x0, yy + 44, x0 + 120, yy + 164), ring=P["acc"])
            d = ImageDraw.Draw(img, "RGBA")
            hx = x0 + 150
        d.text((hx, yy + 84), h.get("big", ""), font=F("black", 34), fill=P["acc"], anchor="ls")
        if h.get("move"):
            m = h["move"]
            d.text((hx + d.textlength(h.get("big", ""), font=F("black", 34)) + 16, yy + 82), f"▲{m}" if m > 0 else f"▼{-m}",
                   font=F("bold", 24), fill=P["acc"] if m > 0 else (255, 128, 112), anchor="ls")
        d.text((hx, yy + 132), h["name"], font=_fit(d, h["name"], "xb", 46, box[2] - 40 - hx), fill=P["cream"], anchor="ls")
        if h.get("sub"):
            d.text((hx, yy + 166), h["sub"], font=_fit(d, h["sub"], "med", 26, box[2] - 40 - hx), fill=P["soft"], anchor="ls")
        ry = yy + 200
        for left, name, right in s.get("rows", [])[:3 if len(secs) > 1 else 8]:
            if ry + 40 > box[3] - 10:
                break
            d.line([(x0, ry - 8), (box[2] - 36, ry - 8)], fill=(255, 255, 255, 40), width=1)
            d.text((x0, ry + 28), str(left), font=F("black", 28), fill=P["acc"], anchor="ls")
            nx = x0 + max(70, int(d.textlength(str(left), font=F("black", 28))) + 22)
            d.text((nx, ry + 28), name, font=_fit(d, name, "semi", 30, 520), fill=P["cream"], anchor="ls")
            d.text((box[2] - 36, ry + 28), right, font=_fit(d, right, "semi", 26, 300), fill=P["soft"], anchor="rs")
            ry += 52
        y += each + 24
    if d_.get("foot"):
        d.text((MX, H - 84), d_["foot"], font=_fit(d, d_["foot"], "med", 22, W - 2 * MX), fill=P["soft"], anchor="ls")
    cr = [c for c in d_.get("credits") or [] if c]
    import photo_cards
    _footer(img, d, P, photo_cards.credit_join(*cr) if cr else None)
    img.convert("RGB").save(out, quality=94)
    return out
