"""Stories 1080x1920 com o mesmo desenho dos posts (modern_cards): foto a toda a altura, Inter Black condensado, verde e lima.
Zonas seguras do Instagram: nada de importante acima de y=230 nem abaixo de y=1640.
Cada função devolve (imagem RGB, tags) com tags = [{"username", "x", "y"}] para marcar os jogadores na story."""
from PIL import Image, ImageDraw, ImageOps

import modern_cards as mc

W, H = 1080, 1920
MX = 80
P = mc.PALETTE["tennis"]
BG, MID, ACC, CREAM, SOFT = P["bg"], P["mid"], P["acc"], P["cream"], P["soft"]
TOP, BOTTOM = 240, 1620
SITE = {"tennis": "beyond100tennis.com", "padel": "beyond100tennis.com/padel"}
_SPORT = "tennis"


def use(sport):
    """Muda as cores e a marca (ténis: verde; padel: azul), como nos posts."""
    global P, BG, MID, ACC, CREAM, SOFT, _SPORT
    _SPORT = sport
    P = mc.PALETTE[sport]
    BG, MID, ACC, CREAM, SOFT = P["bg"], P["mid"], P["acc"], P["cream"], P["soft"]


def _grad_bg():
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(MID[i] + (BG[i] - MID[i]) * t) for i in range(3)) + (255,))
    return img


def _court_lines(img, alpha=22):
    """Linhas de campo em perspetiva, muito discretas (textura de fundo)."""
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    c = CREAM + (alpha,)
    d.line([(W * 0.18, H), (W * 0.40, H * 0.30)], fill=c, width=4)
    d.line([(W * 0.82, H), (W * 0.60, H * 0.30)], fill=c, width=4)
    d.line([(W * 0.40, H * 0.30), (W * 0.60, H * 0.30)], fill=c, width=4)
    d.line([(W * 0.31, H * 0.58), (W * 0.69, H * 0.58)], fill=c, width=4)
    d.line([(W * 0.5, H * 0.58), (W * 0.5, H)], fill=c, width=4)
    return Image.alpha_composite(img, ov)


def _brand(d, y, right=None):
    d.text((MX, y), P["brand"], font=mc.F("black", 34), fill=CREAM, anchor="ls")
    if right:
        f = mc.F("bold", 24)
        tw = d.textlength(right, font=f) + 30
        d.rounded_rectangle([W - MX - tw, y - 36, W - MX, y + 8], radius=22, outline=CREAM, width=2)
        d.text((W - MX - tw / 2, y - 14), right, font=f, fill=CREAM, anchor="mm")


def _footer(d, credit=None):
    d.text((MX, BOTTOM), P["follow"], font=mc.F("semi", 28), fill=CREAM, anchor="ls")
    d.text((W - MX, BOTTOM), SITE[_SPORT], font=mc.F("semi", 28), fill=ACC, anchor="rs")
    credit = " ".join((credit or "").split())
    if credit:
        d.text((W / 2, BOTTOM + 40), credit, font=mc._fit(d, credit, "med", 18, W - 2 * MX, 11), fill=SOFT, anchor="ms")


def _sets(d, x, y, sets, size=64, gap=12, align="l"):
    """Caixas set a set: lima quando o vencedor ganhou o set. sets = [(vencedor, vencido)]. Devolve a largura."""
    bw = int(size * 1.55)
    total = len(sets) * bw + (len(sets) - 1) * gap
    if align == "r":
        x -= total
    for a, b in sets:
        won = a > b
        if won:
            d.rounded_rectangle([x, y, x + bw, y + size + 18], radius=16, fill=ACC)
        else:
            d.rounded_rectangle([x, y, x + bw, y + size + 18], radius=16, outline=CREAM, width=3)
        fg = BG if won else CREAM
        d.text((x + bw / 2, y + (size + 18) / 2), f"{a}-{b}", font=mc.F("black", int(size * 0.62)), fill=fg, anchor="mm")
        x += bw + gap
    return total


def _circle(img, fp, name, box, ring=None):
    x, y, s = box
    if fp:
        ph = ImageOps.fit(Image.open(fp).convert("RGB"), (s, s), Image.LANCZOS, centering=(0.5, 0.22))
    else:
        ph = Image.new("RGB", (s, s), MID)
        dd = ImageDraw.Draw(ph)
        ini = ("·".join(x.strip()[:1] for x in name.split("/")) if "/" in name else "".join(w[0] for w in name.split()[:2])).upper()
        dd.text((s / 2, s / 2), ini, font=mc.F("black", int(s * 0.38)), fill=SOFT, anchor="mm")
    mk = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mk).ellipse([0, 0, s - 1, s - 1], fill=255)
    if ring:
        ImageDraw.Draw(img).ellipse([x - 6, y - 6, x + s + 6, y + s + 6], fill=ring)
    img.paste(ph, (x, y), mk)


def _tag(handle, x, y):
    h = (handle or "").lstrip("@").strip()
    return [{"username": h, "x": round(min(max(x / W, 0.05), 0.95), 3), "y": round(min(max(y / H, 0.05), 0.95), 3)}] if h else []


# ------------------------------------------------------------------ campeão
def champion(c):
    """c = {name, rank, handle, photo, credit, level, tournament, date, opp, opp_rank, sets:[(a,b)]}"""
    img = Image.new("RGBA", (W, H), BG + (255,))
    if c.get("photo"):
        img.alpha_composite(mc._photo(c["photo"], (W, H), centering=(0.5, 0.2)))
    else:
        img = _court_lines(_grad_bg(), 30)
    img = mc._grad(img, 0, 520, (0, 0, 0), 170, 0)
    img = mc._grad(img, 820, H, BG, 0, 252)
    d = ImageDraw.Draw(img, "RGBA")
    _brand(d, TOP + 30, c.get("date"))
    mc._chips(d, MX, TOP + 70, [c.get("level"), (c.get("tournament") or "").upper()], P, size=26)
    # bloco de baixo para cima
    y = 1300
    mc._paste_sq(img, c.get("title") or "CHAMPION", "black", 250, ACC + (255,), MX - 6, y - 270, W - 2 * MX + 12, anchor="lb")
    mc._paste_sq(img, (c["name"] or "").upper(), "black", 150, CREAM + (255,), MX, y - 40, W - 2 * MX, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    meta = "  ·  ".join(x for x in [f"#{c['rank']}" if c.get("rank") else "", c.get("handle") or ""] if x)
    d.text((MX, y + 6), meta, font=mc.F("semi", 30), fill=SOFT, anchor="ls")
    d.text((MX, y + 80), (c.get("round") or "FINAL").upper(), font=mc.F("bold", 24), fill=SOFT, anchor="ls")
    _sets(d, MX, y + 100, c["sets"], size=70)
    opp = f"def. {c.get('opp') or ''}" + (f"  #{c['opp_rank']}" if c.get("opp_rank") else "")
    d.text((MX, y + 250), opp, font=mc._fit(d, opp, "semi", 34, W - 2 * MX), fill=CREAM, anchor="ls")
    _footer(d, c.get("credit"))
    return img.convert("RGB"), _tag(c.get("handle"), W / 2, 700)


# ------------------------------------------------------------------ resultados do dia
def results(day_label, rows):
    """rows = [{name, rank, handle, photo, credit, opp, opp_rank, sets, label (nível · torneio), round}], o 1.º é o destaque."""
    hero, rest = rows[0], rows[1:4]
    img = _grad_bg()
    if hero.get("photo"):
        img.alpha_composite(mc._photo(hero["photo"], (W, 1060), centering=(0.5, 0.2)), (0, 0))
    img = mc._grad(img, 0, 480, (0, 0, 0), 170, 0)
    img = mc._grad(img, 560, 1060, BG, 0, 255).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    _brand(d, TOP + 30, day_label)
    mc._paste_sq(img, "TODAY'S", "black", 120, CREAM + (255,), MX, TOP + 70, 600)
    mc._paste_sq(img, "RESULTS", "black", 120, ACC + (255,), MX, TOP + 170, 600)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, 790), (hero.get("label") or "").upper(), font=mc._fit(d, (hero.get("label") or "").upper(), "bold", 26, W - 2 * MX), fill=ACC, anchor="ls")
    mc._paste_sq(img, hero["name"].upper(), "black", 120, CREAM + (255,), MX, 920, W - 2 * MX, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    sub = f"def. {hero.get('opp') or ''}" + (f"  #{hero['opp_rank']}" if hero.get("opp_rank") else "")
    if hero.get("handle"):
        sub += f"   {hero['handle']}"
    d.text((MX, 966), sub, font=mc._fit(d, sub, "semi", 28, W - 2 * MX), fill=SOFT, anchor="ls")
    _sets(d, MX, 992, hero["sets"], size=56)
    tags = _tag(hero.get("handle"), W / 2, 500)
    y = 1130
    for r in rest:
        d.rounded_rectangle([MX - 20, y, W - MX + 20, y + 140], radius=28, fill=(255, 255, 255, 14), outline=(255, 255, 255, 34), width=2)
        _circle(img, r.get("photo"), r["name"], (MX, y + 20, 100))
        d = ImageDraw.Draw(img, "RGBA")
        lab = (r.get("label") or "").upper()
        d.text((MX + 124, y + 42), lab, font=mc._fit(d, lab, "bold", 20, 470, 12), fill=ACC, anchor="ls")
        d.text((MX + 124, y + 86), r["name"], font=mc._fit(d, r["name"], "black", 38, 470, 20), fill=CREAM, anchor="ls")
        o = f"d. {r.get('opp') or ''}"
        d.text((MX + 124, y + 122), o, font=mc._fit(d, o, "med", 24, 470, 14), fill=SOFT, anchor="ls")
        _sets(d, W - MX, y + 44, r["sets"], size=34, gap=8, align="r")
        tags += _tag(r.get("handle"), MX + 50, y + 70)
        y += 160
    credits = " · ".join(dict.fromkeys(x.get("credit") for x in rows[:4] if x.get("credit") and x.get("photo")))
    _footer(d, ("Photos: " + credits) if credits else None)
    return img.convert("RGB"), tags


# ------------------------------------------------------------------ jogos a seguir hoje
def watch(day_label, matches):
    """matches = [{time ('16:30'), label (torneio · ronda), a:{name, rank, handle, photo, credit}, b:{...}}] (máx. 3)."""
    img = _court_lines(_grad_bg()).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    _brand(d, TOP + 30, day_label)
    mc._paste_sq(img, "ON COURT", "black", 130, CREAM + (255,), MX, TOP + 70, W - 2 * MX)
    mc._paste_sq(img, "TODAY", "black", 130, ACC + (255,), MX, TOP + 190, W - 2 * MX)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((MX, TOP + 360), "Matches to watch · times in UTC", font=mc.F("semi", 28), fill=SOFT, anchor="ls")
    tags, y, s = [], 640, 168
    for m in matches[:3]:
        d.rounded_rectangle([MX - 30, y, W - MX + 30, y + 300], radius=36, fill=(0, 0, 0, 60), outline=(255, 255, 255, 34), width=2)
        for side, cx in (("a", MX + 130), ("b", W - MX - 130)):
            p = m[side]
            _circle(img, p.get("photo"), p["name"], (int(cx - s / 2), y + 26, s), ring=ACC if side == "a" else CREAM)
            tags += _tag(p.get("handle"), cx, y + 26 + s / 2)
            d = ImageDraw.Draw(img, "RGBA")
            rk = f"#{p['rank']}" if p.get("rank") else ""
            if "/" in p["name"]:                                     # padel: um nome por linha
                a, b = [x.strip().upper() for x in p["name"].split("/", 1)]
                d.text((cx, y + 236), a, font=mc._fit(d, a, "black", 28, 270, 16), fill=CREAM, anchor="ms")
                d.text((cx, y + 266), b, font=mc._fit(d, b, "black", 28, 270, 16), fill=CREAM, anchor="ms")
                if rk:
                    d.text((cx, y + 292), rk, font=mc.F("med", 20), fill=SOFT, anchor="ms")
            else:
                parts = p["name"].split()
                first, rest = (parts[0], " ".join(parts[1:]).upper()) if len(parts) > 1 else ("", p["name"].upper())
                sub = "  ·  ".join(x for x in [first, rk] if x)
                d.text((cx, y + 228), rest, font=mc._fit(d, rest, "black", 34, 270, 18), fill=CREAM, anchor="ms")
                d.text((cx, y + 266), sub, font=mc._fit(d, sub, "med", 22, 270, 12), fill=SOFT, anchor="ms")
        cx = W / 2
        d.text((cx, y + 100), "VS", font=mc.F("black", 44), fill=SOFT, anchor="ms")
        d.text((cx, y + 180), m.get("time") or "TBC", font=mc.F("black", 62), fill=ACC, anchor="ms")
        lab = (m.get("label") or "").upper()
        d.text((cx, y + 226), lab, font=mc._fit(d, lab, "bold", 20, 300, 11), fill=SOFT, anchor="ms")
        y += 320
    credits = " · ".join(dict.fromkeys(p.get("credit") for m in matches[:3] for p in (m["a"], m["b"]) if p.get("credit") and p.get("photo")))
    _footer(d, ("Photos: " + credits) if credits else None)
    return img.convert("RGB"), tags


# ------------------------------------------------------------------ Players (16/12/2026)
def spotlight(c):
    """Story "Player spotlight" (v2): foto num cartão grande, nome a duas cores, 3 números e botão para seguir.
    c = {name, rank, tour, handle, photo, credit, country, record:(w,l), last:{sets, tournament}}"""
    img = _court_lines(_grad_bg(), 18)
    d = ImageDraw.Draw(img, "RGBA")
    _brand(d, TOP - 10)
    f = mc.F("black", 26); t = "PLAYER SPOTLIGHT"
    tw = d.textlength(t, font=f) + 44
    d.rounded_rectangle([W - MX - tw, TOP - 50, W - MX, TOP + 4], radius=27, fill=ACC)
    d.text((W - MX - tw / 2, TOP - 23), t, font=f, fill=BG, anchor="mm")
    # foto
    x0, y0, x1, y1 = 60, TOP + 50, W - 60, 1190
    ph = mc._photo(c["photo"], (x1 - x0, y1 - y0), centering=(0.5, 0.25)).convert("RGBA")
    ph = mc._grad(ph, int((y1 - y0) * 0.55), y1 - y0, (0, 0, 0), 0, 210)
    m = Image.new("L", ph.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, ph.width - 1, ph.height - 1], radius=48, fill=255)
    img.paste(ph, (x0, y0), m)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0, x1, y1], radius=48, outline=ACC + (255,), width=5)
    first, last = (c["name"].split()[0], " ".join(c["name"].split()[1:]) or c["name"])
    d.text((x0 + 50, y1 - 175), first, font=mc._fit(d, first, "bold", 64, x1 - x0 - 100), fill=CREAM, anchor="ls")
    mc._paste_sq(img, last.upper(), "black", 150, ACC + (255,), x0 + 46, y1 - 40, x1 - x0 - 92, anchor="lb")
    d = ImageDraw.Draw(img, "RGBA")
    meta = "  ·  ".join(x for x in [c.get("country") or "", c.get("tour") or ""] if x.strip())
    d.text((MX, 1262), meta, font=mc.F("semi", 34), fill=SOFT, anchor="ls")
    # 3 números
    tiles = []
    if c.get("rank"):
        tiles.append((f"#{c['rank']}", ((c.get("tour") or "") + " ranking").strip()))
    if c.get("record"):
        tiles.append((f"{c['record'][0]}–{c['record'][1]}", "W–L we tracked"))
    if c.get("last"):
        tiles.append((c["last"]["sets"], "latest win · " + (c["last"].get("tournament") or "")))
    n = max(1, len(tiles)); gap = 20
    tw = (W - 2 * MX - gap * (n - 1)) / n
    x = MX
    for k, (a, b) in enumerate(tiles):
        big = k == n - 1
        d.rounded_rectangle([x, 1295, x + tw, 1465], radius=32, fill=(MID + (255,)))
        d.text((x + 30, 1390), a, font=mc._fit(d, a, "black", 64, tw - 60), fill=ACC if big else CREAM, anchor="ls")
        d.text((x + 30, 1437), b, font=mc._fit(d, b, "semi", 24, tw - 60), fill=SOFT, anchor="ls")
        x += tw + gap
    if c.get("handle"):
        t = f"Follow {c['handle']}"
        fb = mc._fit(d, t, "black", 44, W - 2 * MX - 80)
        bw = d.textlength(t, font=fb) + 90
        d.rounded_rectangle([W / 2 - bw / 2, 1485, W / 2 + bw / 2, 1565], radius=50, fill=CREAM)
        d.text((W / 2, 1525), t, font=fb, fill=BG, anchor="mm")
    _footer(d, c.get("credit"))
    return img.convert("RGB"), _tag(c.get("handle"), W / 2, 650)
