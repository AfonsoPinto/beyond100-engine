"""Season in review 2026 (série de dezembro, aprovada pelo Afonso a 19/11/2026). Sem IA.

Dados: páginas "2026 ATP Tour" e "2026 WTA Tour" da Wikipedia (tabelas "Titles won by player", "Titles information",
rankings de fim de ano) — factos, com a fonte no cartão. O ESPN foi posto de parte: misturava WTA 125 e faltavam torneios.

  python season_review.py titles out.png      cartão "Most titles" (ATP e WTA); também first, top20, nations, numbers
  python season_review.py data                imprime o resumo dos dados (para conferir)
  python season_review.py post out            na terça certa de dezembro (a partir das 18h), põe o cartão da semana na fila

Calendário (Afonso, 19/11/2026): terças às 18h — 1/12 titles, 8/12 first, 15/12 top20, 22/12 nations, 29/12 numbers."""
import html
import json
import os
import re
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFilter

import modern_cards as mc

W, H = 1080, 1350
PAGES = {"atp": "2026_ATP_Tour", "wta": "2026_WTA_Tour"}
CACHE = "season_2026_wiki.json"
SRC = "Data: Wikipedia, 2026 ATP Tour & 2026 WTA Tour (tour-level singles)"


def _get(page):
    u = f"https://en.wikipedia.org/w/api.php?action=parse&page={page}&prop=text&format=json&formatversion=2"
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Beyond100Bot/1.0 (beyond100tennis.com)"}), timeout=40) as r:
        return json.load(r)["parse"]["text"]


def _txt(c):
    c = re.sub(r"<sup.*?</sup>", "", c, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()


def _tables(t):
    for m in re.finditer(r"<table[^>]*>(.*?)</table>", t, re.S):
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S)
        hdr = [_txt(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", rows[0] if rows else "", re.S)]
        yield hdr, rows


def titles(lg):
    """[(jogador, país, n.º de títulos de singulares, [torneios])] da tabela "Titles won by player":
    cada título é uma ligação "2026 <torneio> – (Men's/Women's) singles"; contam-se essas ligações."""
    t = page(lg)
    k = t.find('id="Titles_won_by_player"')
    if k < 0:
        return []
    tb = re.search(r"<table[^>]*>(.*?)</table>", t[k:], re.S).group(1)
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
        if "<td" not in r:
            continue
        cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        name = None
        for c in cells[:3]:
            a = re.findall(r'<a [^>]*href="/wiki/[^"]+"[^>]*title="([^"]+)"[^>]*>[^<●]+</a>', c)
            if a:
                name = html.unescape(a[0]); break
        if not name:
            continue
        ctry = re.search(r'<abbr title="([^"]+)">([A-Z]{3})</abbr>', r)
        evs = [html.unescape(x) for x in re.findall(r'title="(2026 [^"]+?) – (?:Men&#39;s |Women&#39;s )?[Ss]ingles"', r)]
        evs = [re.sub(r"^2026 ", "", e) for e in evs]
        if evs:
            out.append((name, ctry.group(2) if ctry else "", len(evs), evs))
    return sorted(out, key=lambda x: -x[2])


_PAGE = {}


def page(lg):
    if lg not in _PAGE:
        _PAGE[lg] = _get(PAGES[lg])
    return _PAGE[lg]


def _anchor_seg(t, anchor, stop=None, n=60000):
    k = t.find(f'id="{anchor}"')
    if k < 0:
        return ""
    seg = t[k:k + n]
    if stop:
        e = seg.find(stop, 50)
        if e > 0:
            seg = seg[:e]
    return seg


def first_titles(lg):
    """Primeiros títulos da carreira em singulares em 2026: [(nome, país, idade, torneio)] (secção "Titles information")."""
    seg = _anchor_seg(page(lg), "Titles_information", stop="Doubles")
    out = []
    for li in re.findall(r"<li>(.*?)</li>", seg, re.S):
        a = re.search(r'<a [^>]*title="([^"]+)"[^>]*>[^<]+</a>', re.sub(r'<span class="flagicon">.*?</span>', "", li, flags=re.S))
        age = re.search(r"\(\s*(\d+)\s*years", _txt(li))
        ctry = re.search(r'<img alt="([^"]+)"', li) or re.search(r'flagicon[^>]*>.*?title="([^"]+)"', li, re.S)
        txt = _txt(li)
        city = re.search(r"\)\s*[–-]\s*([^()]+?)\s*\(", txt)
        if a:
            out.append((html.unescape(a.group(1)), html.unescape(ctry.group(1)) if ctry else "", int(age.group(1)) if age else None,
                        city.group(1).strip() if city else ""))
    return out


def nations(lg):
    """[(país, títulos de singulares)] da tabela "Titles won by nation". A coluna certa é a que soma o total de títulos
    de singulares da tabela dos jogadores (assim não dependemos da ordem das colunas)."""
    t = page(lg)
    k = t.find('id="Titles_won_by_nation"')
    if k < 0:
        return []
    tb = re.search(r"<table[^>]*>(.*?)</table>", t[k:], re.S).group(1)
    rows = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
        if "<td" not in r:
            continue
        nat = re.search(r'<a [^>]*href="/wiki/[^"]+"[^>]*>([^<●]{3,})</a>', re.sub(r'<span class="flagicon">.*?</span>', "", r, flags=re.S))
        cells = [_txt(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        nums = [int(c) for c in cells if c.isdigit()]
        if nat and nums:
            rows.append((html.unescape(nat.group(1)), nums))
    total = sum(x[2] for x in titles(lg))
    for back in (2, 3, 1, 4):
        col = [(n, nums[-back]) for n, nums in rows if len(nums) >= back]
        if col and sum(v for _, v in col) == total:
            return sorted([x for x in col if x[1] > 0], key=lambda x: -x[1])
    print(f"Nações {lg}: nenhuma coluna soma {total} títulos; não uso.")
    return []


def _rank_table(t, title_start):
    """Linhas (posição, nome, células) da primeira tabela cujo cabeçalho começa por title_start
    (ou, com title_start=None, a primeira tabela de ranking de singulares que não seja a Race)."""
    for m in re.finditer(r"<table[^>]*>(.*?)</table>", t, re.S):
        body = m.group(1)
        head = _txt(body[:600]).lower()
        if title_start and not head.startswith(title_start.lower()):
            continue
        if not title_start and not ("ranking" in head and "singles" in head and "race" not in head and "double" not in head.split("player")[0]):
            continue
        rows = []
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
            cells = [_txt(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            a = [x for x in re.findall(r'<a [^>]*href="/wiki/[^"]+"[^>]*title="([^"]+)"[^>]*>[^<]+</a>', re.sub(r'<span class="flagicon">.*?</span>', "", r, flags=re.S))
                 if not x.startswith("List of") and not x.startswith("Help:")]
            if cells and cells[0].isdigit() and a:
                rows.append((int(cells[0]), html.unescape(a[0]), cells))
        if rows:
            return rows
    return []


def top20(lg, year=2026):
    t = page(lg) if year == 2026 else _get(f"{year}_{lg.upper()}_Tour")
    for title in ("WTA Singles Year-End Rankings", "ATP rankings (singles)", "ATP Singles Year-End", "WTA rankings (singles)", None):
        rows = _rank_table(t, title)
        if rows:
            return [(n, name) for n, name, _ in rows][:20]
    return []


def prize(lg):
    rows = _rank_table(page(lg), "Prize money")
    out = []
    for n, name, cells in rows[:3]:
        money = next((c for c in reversed(cells) if c.startswith("$") or re.fullmatch(r"[\d,]{6,}", c.replace("$", ""))), "")
        out.append((name, money))
    return out


def data():
    if os.path.exists(CACHE):
        return json.load(open(CACHE, encoding="utf-8"))
    d = {"titles": {lg: titles(lg) for lg in PAGES}, "first": {lg: first_titles(lg) for lg in PAGES},
         "nations": {lg: nations(lg) for lg in PAGES}, "top20": {lg: top20(lg) for lg in PAGES},
         "top20_2025": {lg: top20(lg, 2025) for lg in PAGES}, "prize": {lg: prize(lg) for lg in PAGES}}
    json.dump(d, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    return d


NICK = {"French Open": "Roland Garros", "Wimbledon Championships": "Wimbledon", "Australian Open": "Australian Open", "US Open": "US Open",
        "BNP Paribas Open": "Indian Wells", "Mutua Madrid Open": "Madrid", "Italian Open": "Rome", "Monte-Carlo Masters": "Monte-Carlo",
        "Rolex Paris Masters": "Paris", "Rolex Shanghai Masters": "Shanghai", "National Bank Open": "Canada", "Cincinnati Open": "Cincinnati",
        "Miami Open": "Miami", "Grand Prix Hassan II": "Marrakech", "Grand Prix SAR La Princesse Lalla Meryem": "Rabat", "Qatar TotalEnergies Open": "Doha", "Qatar ExxonMobil Open": "Doha", "Dubai Tennis Championships": "Dubai",
        "Porsche Tennis Grand Prix": "Stuttgart", "Upper Austria Ladies Linz": "Linz", "Erste Bank Open": "Vienna", "Japan Open Tennis Championships": "Tokyo"}


def short_event(e):
    """Nome curto do torneio, sem patrocinadores ("BNP Paribas Open" -> "Indian Wells")."""
    return NICK.get(e) or re.sub(r"\s+(International|Championships|Open|Tennis|Grand Prix|Ladies)\b.*$", "", e).strip() or e


# ------------------------------------------------------------------ desenho "Wrapped" (moderno)
BG, MID, ACC, CREAM, SOFT = (6, 24, 19), (14, 58, 45), (217, 242, 61), (247, 242, 230), (150, 178, 165)


def _canvas():
    img = Image.new("RGBA", (W, H), BG + (255,))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([-300, -420, 820, 520], fill=(40, 120, 80, 150))
    g.ellipse([520, 760, 1500, 1700], fill=(217, 242, 61, 60))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(140)))
    big = mc._squeeze("2026", "black", 560, (247, 242, 230, 16), sx=0.8)          # "2026" gigante em fundo
    img.alpha_composite(big, (W - big.width + 60, 250))
    import random
    rnd = random.Random(7)
    noise = Image.new("RGBA", (W, H), (0, 0, 0, 0))                                  # grão subtil
    nd = noise.load()
    for _ in range(26000):
        x, y = rnd.randrange(W), rnd.randrange(H)
        nd[x, y] = (255, 255, 255, rnd.randrange(6, 20))
    img.alpha_composite(noise)
    return img


def _pill(d, x, y, text, fill, fg, size=26):
    f = mc.F("xb", size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + 36, y + size + 22], radius=(size + 22) // 2, fill=fill)
    d.text((x + 18, y + (size + 22) / 2), text, font=f, fill=fg, anchor="lm")
    return x + w + 36


SHOWN = []          # 16/12/2026: jogadores com foto no cartão, para os marcar no post


def _avatar(name, size):
    if name not in SHOWN:
        SHOWN.append(name)
    try:
        import features
        fp, cr = features._hero_photo(name)
    except Exception:
        fp, cr = None, None
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    if fp:
        ph = mc._photo(fp, (size, size))
    else:
        ph = Image.new("RGBA", (size, size), MID + (255,))
        ini = "".join(w[0] for w in name.split()[:2]).upper()
        ImageDraw.Draw(ph).text((size / 2, size / 2), ini, font=mc.F("black", int(size * 0.38)), fill=CREAM, anchor="mm")
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(ph, (0, 0), m)
    return out, cr


def titles_card(out):
    d0 = data()["titles"]
    img = _canvas()
    d = ImageDraw.Draw(img)
    x = _pill(d, 64, 64, "BEYOND100", CREAM, BG)
    _pill(d, x + 12, 64, "2026 IN REVIEW", ACC, BG)
    mc._paste_sq(img, "MOST", "black", 190, CREAM, 60, 140, 900, sx=0.74)
    mc._paste_sq(img, "TITLES", "black", 190, ACC, 60, 300, 900, sx=0.74)
    d = ImageDraw.Draw(img)
    d.text((66, 480), "Tour-level singles titles this season", font=mc.F("semi", 32), fill=SOFT)
    credits = []
    y = 548
    for lg in ("atp", "wta"):
        rows = d0.get(lg) or []
        if not rows:
            continue
        top = rows[0][2]
        d.text((64, y), lg.upper(), font=mc.F("black", 30), fill=ACC)
        d.line([(140, y + 18), (W - 64, y + 18)], fill=(70, 110, 92), width=2)
        y += 50
        for i, (name, ctry, n, evs) in enumerate(rows[:3]):
            lead = n == top
            h = 96 if i == 0 else 74
            av, cr = _avatar(name, h - 12)
            if cr:
                credits.append(cr)
            bx = 64 + h + 4
            maxw = W - 64 - 110 - bx
            bw = max(int(maxw * n / top), 300)
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(ov).rounded_rectangle([bx, y, bx + bw, y + h - 12], radius=(h - 12) // 2,
                                                 fill=(ACC + (255,)) if lead else (247, 242, 230, 30))
            img.alpha_composite(ov)
            img.alpha_composite(av, (64, y))
            d = ImageDraw.Draw(img)
            fg = BG if lead else CREAM
            nm = f"{name}  {ctry}" if ctry else name
            if i == 0 and evs:
                d.text((bx + 28, y + (h - 12) / 2 - 15), name, font=mc._fit(d, name, "xb", 38, bw - 50), fill=fg, anchor="lm")
                ev = " · ".join(short_event(e) for e in evs[:3])
                d.text((bx + 28, y + (h - 12) / 2 + 22), ev, font=mc._fit(d, ev, "semi", 22, bw - 50, 14), fill=(BG + (200,)) if lead else SOFT, anchor="lm")
            else:
                d.text((bx + 26, y + (h - 12) / 2), name, font=mc._fit(d, name, "bold", 30, bw - 46), fill=fg, anchor="lm")
            d.text((W - 64, y + (h - 12) / 2), str(n), font=mc.F("black", 76 if i == 0 else 56), fill=CREAM if lead else ACC, anchor="rm")
            y += h + 6
        y += 26
    _foot(img, credits)
    img.convert("RGB").save(out, quality=92)
    return out


def _head(img, l1, l2, sub, top=64):
    d = ImageDraw.Draw(img)
    x = _pill(d, 64, top, "BEYOND100", CREAM, BG)
    _pill(d, x + 12, top, "2026 IN REVIEW", ACC, BG)
    mc._paste_sq(img, l1, "black", 170, CREAM, 60, top + 76, 950, sx=0.74)
    mc._paste_sq(img, l2, "black", 170, ACC, 60, top + 222, 950, sx=0.74)
    d = ImageDraw.Draw(img)
    d.text((66, top + 392), sub, font=mc._fit(d, sub, "semi", 30, W - 130), fill=SOFT)
    return top + 450


def _foot(img, credits, src=None):
    d = ImageDraw.Draw(img)
    d.text((64, H - 92), "@beyond100.tennis", font=mc.F("bold", 30), fill=CREAM, anchor="lm")
    d.text((64, H - 52), (src or SRC).replace(" (tour-level singles)", ""), font=mc.F("med", 18), fill=SOFT, anchor="lm")
    if credits:                                                      # créditos das fotos numa faixa própria (não tapam a marca)
        cr = "Photos: " + " · ".join(dict.fromkeys(" ".join(str(c).replace("Photo: ", "").replace("Foto: ", "").split()) for c in credits if c))
        f = mc.F("med", 14)
        words, lines, cur = cr.split(" "), [], ""
        for w in words:
            if d.textlength(cur + " " + w, font=f) > W - 128 and cur:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        for i, ln in enumerate(lines[-3:]):
            d.text((64, H - 150 + i * 18 - 18 * (min(len(lines), 3) - 1)), ln, font=f, fill=SOFT, anchor="lm")


def _glass(img, box, a=26, r=28, fill=None):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(box, radius=r, fill=fill or (247, 242, 230, a))
    img.alpha_composite(ov)


def first_card(out):
    D = data()["first"]
    img = _canvas()
    n_all = sum(len(v) for v in D.values())
    y = _head(img, "FIRST", "TITLES", f"{n_all} players won their first tour-level title in 2026")
    credits = []
    allp = [(p, lg) for lg in ("atp", "wta") for p in D.get(lg) or [] if p[2]]
    young = min(allp, key=lambda x: x[0][2]) if allp else None
    colw = (W - 128 - 24) // 2
    for c, lg in enumerate(("atp", "wta")):
        x0 = 64 + c * (colw + 24)
        yy = y
        d = ImageDraw.Draw(img)
        d.text((x0, yy), lg.upper(), font=mc.F("black", 28), fill=ACC)
        yy += 46
        for (name, ctry, age, city) in (D.get(lg) or [])[:7]:
            hot = young and young[0][0] == name
            _glass(img, [x0, yy, x0 + colw, yy + 66], a=30, r=33, fill=(ACC + (255,)) if hot else None)
            av, cr = _avatar(name, 54)
            if cr:
                credits.append(cr)
            img.alpha_composite(av, (x0 + 6, yy + 6))
            d = ImageDraw.Draw(img)
            fg, sf = (BG, BG) if hot else (CREAM, SOFT)
            d.text((x0 + 72, yy + 20), name, font=mc._fit(d, name, "bold", 24, colw - 90, 14), fill=fg, anchor="lm")
            sub = (f"{age} · " if age else "") + city + ("  · YOUNGEST" if hot else "")
            d.text((x0 + 72, yy + 46), sub, font=mc._fit(d, sub, "semi", 19, colw - 90, 12), fill=sf, anchor="lm")
            yy += 74
    _foot(img, credits)
    img.convert("RGB").save(out, quality=92)
    return out


def newtop20_card(out):
    T, T0 = data()["top20"], data()["top20_2025"]
    img = _canvas()
    y = _head(img, "NEW IN", "THE TOP 20", "Inside the top 20 now, outside it at the end of 2025")
    credits = []
    colw = (W - 128 - 24) // 2
    for c, lg in enumerate(("atp", "wta")):
        before = {n for _, n in T0.get(lg) or []}
        new = [(r, n) for r, n in T.get(lg) or [] if n not in before][:6]
        x0 = 64 + c * (colw + 24)
        yy = y
        d = ImageDraw.Draw(img)
        d.text((x0, yy), lg.upper(), font=mc.F("black", 28), fill=ACC)
        yy += 46
        for i, (r, name) in enumerate(new):
            h = 100 if i == 0 else 78
            _glass(img, [x0, yy, x0 + colw, yy + h - 8], a=30, r=(h - 8) // 2, fill=(ACC + (255,)) if i == 0 else None)
            av, cr = _avatar(name, h - 20)
            if cr:
                credits.append(cr)
            img.alpha_composite(av, (x0 + 6, yy + 6))
            d = ImageDraw.Draw(img)
            fg = BG if i == 0 else CREAM
            d.text((x0 + h + 2, yy + (h - 8) / 2), name, font=mc._fit(d, name, "bold", 26 if i == 0 else 23, colw - h - 110, 13), fill=fg, anchor="lm")
            d.text((x0 + colw - 20, yy + (h - 8) / 2), f"#{r}", font=mc.F("black", 48 if i == 0 else 38), fill=BG if i == 0 else ACC, anchor="rm")
            yy += h + 4
    _foot(img, credits)
    img.convert("RGB").save(out, quality=92)
    return out


def nations_card(out):
    T = data()["titles"]
    tally = {}
    for lg in ("atp", "wta"):
        for name, ctry, n, evs in T.get(lg) or []:
            if ctry:
                a = tally.setdefault(ctry, [0, 0]); a[0 if lg == "atp" else 1] += n
    rows = sorted(tally.items(), key=lambda x: -(x[1][0] + x[1][1]))[:8]
    img = _canvas()
    y = _head(img, "NATIONS", "OF THE YEAR", "Tour-level singles titles by country, men and women")
    d = ImageDraw.Draw(img)
    top = sum(rows[0][1]) if rows else 1
    for i, (c, (m, w)) in enumerate(rows):
        h = 66
        bx, maxw = 64 + 96, W - 64 - 110 - 160
        wm, ww = int(maxw * m / top), int(maxw * w / top)
        _glass(img, [64, y, 64 + 80, y + h - 10], r=(h - 10) // 2, fill=(ACC + (255,)) if i == 0 else (247, 242, 230, 30))
        if wm:
            _glass(img, [bx, y, bx + wm, y + h - 10], r=12, fill=ACC + (255,))
        if ww:
            _glass(img, [bx + wm + (4 if wm else 0), y, bx + wm + 4 + ww, y + h - 10], r=12, fill=(247, 242, 230, 200))
        d = ImageDraw.Draw(img)
        d.text((104, y + (h - 10) / 2), c, font=mc.F("black", 24), fill=BG if i == 0 else CREAM, anchor="mm")
        d.text((W - 64, y + (h - 10) / 2), str(m + w), font=mc.F("black", 52 if i == 0 else 40), fill=CREAM if i == 0 else ACC, anchor="rm")
        y += h
    d.rounded_rectangle([64, y + 14, 88, y + 38], radius=6, fill=ACC)
    d.text((98, y + 26), "ATP", font=mc.F("bold", 22), fill=SOFT, anchor="lm")
    d.rounded_rectangle([170, y + 14, 194, y + 38], radius=6, fill=(247, 242, 230))
    d.text((204, y + 26), "WTA", font=mc.F("bold", 22), fill=SOFT, anchor="lm")
    _foot(img, [])
    img.convert("RGB").save(out, quality=92)
    return out


def numbers_tiles():
    """[(número, o que é, quem)] da época."""
    D = data()
    T, F, P, R = D["titles"], D["first"], D["prize"], D["top20"]
    allf = [(p, lg) for lg in ("atp", "wta") for p in F.get(lg) or [] if p[2]]
    young = min(allf, key=lambda x: x[0][2])[0] if allf else None
    tiles = []
    for lg in ("atp", "wta"):
        rows = T.get(lg) or []
        if rows:
            lead = [r for r in rows if r[2] == rows[0][2]]
            tiles.append((str(rows[0][2]), f"most {lg.upper()} titles", " & ".join(r[0].split()[-1] for r in lead[:2])))
    tiles.append((str(sum(len(v) for v in F.values())), "first-time champions", "men and women"))
    if young:
        tiles.append((str(young[2]), "youngest first-time champion", f"{young[0]} · {young[3]}"))
    for lg in ("atp", "wta"):
        if P.get(lg):
            name, money = P[lg][0]
            v = int(re.sub(r"\D", "", money) or 0)
            tiles.append((f"${v / 1e6:.1f}M", f"{lg.upper()} prize money leader", name))
    for lg in ("atp", "wta"):
        if R.get(lg):
            tiles.append(("No.1", f"{lg.upper()} ranking leader", R[lg][0][1]))
    return tiles


@mc._layout("numeros_ano")
def numbers_card(out):
    tiles = numbers_tiles()
    img = _canvas()
    y = _head(img, "2026 IN", "NUMBERS", "The season at a glance")
    gw = (W - 128 - 24) // 2
    for i, (big, lab, who) in enumerate(tiles[:8]):
        c, r = i % 2, i // 2
        x0, y0 = 64 + c * (gw + 24), y + r * 168
        hot = i == 0
        _glass(img, [x0, y0, x0 + gw, y0 + 152], a=28, r=28, fill=(ACC + (255,)) if hot else None)
        d = ImageDraw.Draw(img)
        fg, sf = (BG, BG) if hot else (CREAM, SOFT)
        mc._paste_sq(img, big, "black", 70, ACC if not hot else BG, x0 + 26, y0 + 18, gw - 52, sx=0.8)
        d = ImageDraw.Draw(img)
        d.text((x0 + 28, y0 + 104), lab.upper(), font=mc._fit(d, lab.upper(), "xb", 19, gw - 56, 12), fill=sf, anchor="lm")
        d.text((x0 + 28, y0 + 130), who, font=mc._fit(d, who, "bold", 22, gw - 56, 12), fill=fg, anchor="lm")
    _foot(img, [])
    img.convert("RGB").save(out, quality=92)
    return out


# 10/12/2026 (Afonso aprovou conteúdo de pausa de época): "Challenger kings" — títulos de singulares no ATP Challenger Tour e
# nos WTA 125 (o nosso nicho), da Wikipedia. A temporada Challenger acaba a 20/12.
CH_PAGES = {"atp": ["2026_ATP_Challenger_Tour"], "wta": ["2026_WTA_125_tournaments", "2026_WTA_125_tour"]}
CH_SRC = "Data: Wikipedia, 2026 ATP Challenger Tour & 2026 WTA 125 tournaments (singles)"


def ch_titles(lg):
    """[(jogador, país, títulos de singulares, [])] da tabela por jogador (colunas Total | Player | S | D)."""
    for pg in CH_PAGES[lg]:
        try:
            t = _get(pg)
        except Exception:
            continue
        k = -1
        for anchor in ("Titles_won_by_player", "Statistical_information", "Statistics"):
            k = t.find(f'id="{anchor}"')
            if k >= 0:
                break
        if k < 0:
            continue
        for tb in re.findall(r"<table[^>]*>(.*?)</table>", t[k:k + 400000], re.S)[:4]:
            head = [_txt(h).lower() for h in re.findall(r"<th[^>]*>(.*?)</th>", tb.split("</tr>")[0], re.S)]
            if "player" not in " ".join(head):
                continue
            out = []
            for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S)[1:]:
                cells = [c for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
                name = None
                for c in cells:
                    a = re.findall(r'<a [^>]*href="/wiki/[^"]+"[^>]*title="([^"]+)"[^>]*>[^<]+</a>', c)
                    a = [x for x in a if not re.search(r"\d{4}|tennis|Tour", x)]
                    if a:
                        name = re.sub(r"\s*\(.*?\)$", "", html.unescape(a[0])); break
                if not name:
                    continue
                nums = [int(_txt(c)) for c in cells if re.fullmatch(r"\d{1,2}", _txt(c) or "")]
                ctry = re.search(r'<abbr title="([^"]+)">([A-Z]{3})</abbr>', r) or re.search(r'title="([A-Z][a-z]+(?: [A-Z][a-z]+)*)"><img', r)
                # Total | S | D [| S | D]: o 2.º número é o de singulares
                if len(nums) >= 2:
                    out.append((name, ctry.group(2) if ctry and ctry.lastindex == 2 else "", nums[1], []))
            out = [o for o in out if o[2] > 0]
            if out:
                return sorted(out, key=lambda x: -x[2])
    return []


_CH_ROWS = {}


def ch_rows():
    """Títulos Challenger / WTA 125, lidos uma só vez por execução (cartão e legenda com os mesmos números)."""
    for lg in ("atp", "wta"):
        if not _CH_ROWS.get(lg):
            _CH_ROWS[lg] = ch_titles(lg)
    return _CH_ROWS


def _rounded_photo(name, size, radius=36, centering=(0.5, 0.22)):
    """Foto do jogador num retângulo arredondado (iniciais sobre verde quando não há foto). Devolve (imagem, crédito)."""
    if name not in SHOWN:
        SHOWN.append(name)
    try:
        import features
        fp, cr = features._hero_photo(name)
    except Exception:
        fp, cr = None, None
    w, h = size
    if fp:
        ph = mc._photo(fp, (w, h), centering=centering)
    else:
        ph = Image.new("RGBA", (w, h), MID + (255,))
        ini = "".join(x[0] for x in name.split()[:2]).upper()
        ImageDraw.Draw(ph).text((w / 2, h / 2), ini, font=mc.F("black", int(min(w, h) * 0.3)), fill=CREAM, anchor="mm")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(ph, (0, 0), m)
    return out, cr


def challenger_card(out, rows=None):
    """Desenho v2 (10/12/2026, o Afonso pediu melhor): o rei do ATP Challenger em destaque com foto grande e o número de títulos
    gigante, os seguintes em lista, e as rainhas do WTA 125 em três cartões lado a lado. rows: {"atp": [...], "wta": [...]}."""
    d0 = rows or ch_rows()
    atp, wta = d0.get("atp") or [], d0.get("wta") or []
    img = _canvas()
    d = ImageDraw.Draw(img)
    x = _pill(d, 64, 56, "BEYOND100", CREAM, BG)
    _pill(d, x + 12, 56, "2026 IN REVIEW", ACC, BG)
    mc._paste_sq(img, "CHALLENGER", "black", 132, CREAM, 60, 120, 960, sx=0.72)
    mc._paste_sq(img, "KINGS & QUEENS", "black", 132, ACC, 60, 232, 960, sx=0.72)
    credits = []
    # --- ATP: destaque
    y0 = 392
    d = ImageDraw.Draw(img)
    d.text((64, y0), "ATP CHALLENGER · MOST SINGLES TITLES", font=mc.F("black", 24), fill=SOFT)
    ry = 0  # definido também sem ATP (antes dava UnboundLocalError no cálculo do WTA)
    if atp:
        name, ctry, n, _ = atp[0]
        ph, cr = _rounded_photo(name, (420, 400), centering=(0.5, 0.08))
        if cr:
            credits.append(cr)
        img.alpha_composite(ph, (64, y0 + 40))
        sh = Image.new("RGBA", (420, 400), (0, 0, 0, 0))                     # sombra em baixo para o nome
        for i in range(200):
            ImageDraw.Draw(sh).line([(0, 400 - 200 + i), (420, 400 - 200 + i)], fill=BG + (int(235 * i / 200),))
        m = Image.new("L", (420, 400), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, 419, 399], radius=36, fill=255)
        sh.putalpha(Image.composite(sh.getchannel("A"), Image.new("L", (420, 400), 0), m))
        img.alpha_composite(sh, (64, y0 + 40))
        d = ImageDraw.Draw(img)
        first, last = (name.split()[0], " ".join(name.split()[1:])) if len(name.split()) > 1 else ("", name)
        d.text((92, y0 + 40 + 400 - 96), first, font=mc.F("semi", 28), fill=CREAM, anchor="ls")
        d.text((92, y0 + 40 + 400 - 40), last.upper(), font=mc._fit(d, last.upper(), "black", 44, 360, 22), fill=CREAM, anchor="ls")
        # número gigante + legenda
        big = mc._squeeze(str(n), "black", 230, ACC + (255,), sx=0.9)
        img.alpha_composite(big, (522, y0 + 36))
        d = ImageDraw.Draw(img)
        ty = y0 + 36 + big.height + 8
        d.text((528, ty), "TITLES" + (f"  ·  {ctry}" if ctry else ""), font=mc.F("black", 40), fill=CREAM, anchor="lt")
        # os seguintes
        ry = ty + 84
        rest = [r for r in atp[1:] if r[2] == atp[1][2]][:6] if len(atp) > 1 else []
        step = 50 if len(rest) <= 4 else 204 // len(rest)       # 5 ou 6 empatados: linhas mais baixas, no mesmo espaço
        ph_, fs = step - (8 if step == 50 else 5), 24 if step == 50 else 20
        if rest:
            d.text((528, ry - 34), f"THEN, WITH {rest[0][2]} TITLES", font=mc.F("black", 20), fill=ACC, anchor="lt")
        for i, (nm, c, k, _) in enumerate(rest):
            yy = ry + i * step
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(ov).rounded_rectangle([528, yy, W - 64, yy + ph_], radius=ph_ // 2, fill=(247, 242, 230, 24))
            img.alpha_composite(ov)
            d = ImageDraw.Draw(img)
            t = f"{nm}  {c}" if c else nm
            d.text((548, yy + ph_ // 2), t, font=mc._fit(d, t, "bold", fs, W - 64 - 548 - 20, 14), fill=CREAM, anchor="lm")
    # --- WTA 125: três cartões
    y1 = max(y0 + 40 + 400 + 30, ry + 4 * 50 + 14)
    d = ImageDraw.Draw(img)
    top = wta[0][2] if wta else 0
    queens = [r for r in wta if r[2] == top][:3] or wta[:3]
    d.text((64, y1), f"WTA 125 · {top} TITLES EACH" if len(queens) > 1 and all(q[2] == top for q in queens) else "WTA 125 · MOST SINGLES TITLES",
           font=mc.F("black", 24), fill=SOFT)
    cw, gap = (W - 128 - 2 * 24) // 3, 24
    for i, (nm, c, k, _) in enumerate(queens):
        xx = 64 + i * (cw + gap)
        ph, cr = _rounded_photo(nm, (cw, 200), radius=28)
        if cr:
            credits.append(cr)
        img.alpha_composite(ph, (xx, y1 + 38))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([xx + cw - 74, y1 + 38 + 14, xx + cw - 14, y1 + 38 + 74], radius=30, fill=ACC)
        d.text((xx + cw - 44, y1 + 38 + 44), str(k), font=mc.F("black", 40), fill=BG, anchor="mm")
        last = (nm.split() or [""])[-1].upper() + (f"  {c}" if c else "")
        d.text((xx + 4, y1 + 38 + 200 + 34), last, font=mc._fit(d, last, "black", 32, cw - 8, 16), fill=CREAM, anchor="ls")
    _foot(img, credits, CH_SRC)
    img.convert("RGB").save(out, quality=92)
    return out

def _norm(n):
    import unicodedata
    return " ".join(unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower().replace("-", " ").split())


def youngest(lg, n=5):
    """Campeões de torneios do circuito (singulares) em 2026, do mais novo para o mais velho: [(nome, país, idade, [torneios])].
    Idade atual tirada do ESPN (espn_players.json); se faltar, a da Wikipedia para quem ganhou o primeiro título. (15/12/2026)"""
    try:
        esp = json.load(open("espn_players.json", encoding="utf-8"))
    except (OSError, ValueError):
        esp = {}
    ages = {_norm(v.get("n") or ""): v.get("age") for v in esp.values() if isinstance(v, dict) and v.get("age")}
    for name, _c, age, _city in data()["first"].get(lg) or []:
        if age:
            ages.setdefault(_norm(name), age)
    rows = [(name, c, ages.get(_norm(name)), evs) for name, c, k, evs in data()["titles"].get(lg) or []]
    rows = [r for r in rows if r[2]]
    return sorted(rows, key=lambda r: (r[2], -len(r[3])))[:n]


def youngest_card(out):
    """Sexta 18/12/2026 (Afonso, 15/12): os campeões mais novos de 2026, ATP e WTA lado a lado."""
    img = _canvas()
    y = _head(img, "YOUNGEST", "CHAMPIONS", "The youngest players to win a tour-level singles title in 2026")
    credits, allp = [], []
    cols = {lg: youngest(lg) for lg in ("atp", "wta")}
    for lg, rows in cols.items():
        allp += rows
    yo = min(allp, key=lambda r: r[2]) if allp else None
    colw = (W - 128 - 24) // 2
    for c, lg in enumerate(("atp", "wta")):
        x0 = 64 + c * (colw + 24)
        yy = y
        d = ImageDraw.Draw(img)
        d.text((x0, yy), lg.upper(), font=mc.F("black", 28), fill=ACC)
        yy += 46
        for name, ctry, age, evs in cols[lg]:
            hot = yo and yo[0] == name
            _glass(img, [x0, yy, x0 + colw, yy + 108], a=30, r=40, fill=(ACC + (255,)) if hot else None)
            av, cr = _avatar(name, 88)
            if cr:
                credits.append(cr)
            else:
                print("Mais novos: sem foto para", name)
            img.alpha_composite(av, (x0 + 10, yy + 10))
            d = ImageDraw.Draw(img)
            fg, sf = (BG, BG) if hot else (CREAM, SOFT)
            d.text((x0 + 114, yy + 28), str(age), font=mc.F("black", 44), fill=fg, anchor="lm")
            aw = d.textlength(str(age), font=mc.F("black", 44))
            d.text((x0 + 122 + aw, yy + 34), "YEARS", font=mc.F("xb", 16), fill=sf, anchor="lm")
            d.text((x0 + 114, yy + 64), name, font=mc._fit(d, name, "bold", 24, colw - 130, 14), fill=fg, anchor="lm")
            ev = " · ".join(short_event(e) for e in evs[:3]) + (f" +{len(evs) - 3}" if len(evs) > 3 else "")
            d.text((x0 + 114, yy + 90), ev, font=mc._fit(d, ev, "semi", 18, colw - 130, 12), fill=sf, anchor="lm")
            yy += 118
    _foot(img, credits, "Data: Wikipedia (2026 ATP Tour & 2026 WTA Tour titles) · ages: ESPN")
    img.convert("RGB").save(out, quality=92)
    return out


PLAN = {"2026-12-01": "titles", "2026-12-08": "first", "2026-12-15": "top20", "2026-12-22": "nations", "2026-12-29": "numbers"}
PLAN["2026-12-18"] = "youngest"     # 15/12/2026: sexta, aprovado pelo Afonso ("Post de sexta no ténis - Sim")
PLAN["2026-12-23"] = "challenger"   # 21/12/2026: adiado de 21 para 23/12 às 18h (OK do Afonso), falta aprovar a versão final
CARDS = {"challenger": challenger_card, "titles": titles_card, "first": first_card, "top20": newtop20_card, "nations": nations_card, "numbers": numbers_card, "youngest": youngest_card}


def _names(ns):
    return ns[0] if len(ns) == 1 else ", ".join(ns[:-1]) + " and " + ns[-1]


def challenger_caption(rows=None):
    d0 = rows or ch_rows()
    L = ["2026 in review 👑 The kings and queens of the Challenger season."]
    for lg, lab in (("atp", "ATP Challenger"), ("wta", "WTA 125")):
        r = d0.get(lg) or []
        top = [x[0] for x in r if x[2] == r[0][2]][:3]
        if top:
            L.append(f"{lab}: {_names(top)}, {r[0][2]} " + ("singles titles." if len(top) == 1 else "singles titles each."))
    L.append("Who makes the jump to the main tour in 2027?")
    L.append("Data: Wikipedia (2026 ATP Challenger Tour / 2026 WTA 125 tournaments)")
    L.append("#tennis #beyond100 #2026inreview #atpchallenger #wta125")
    import captions
    return captions._finish("\n".join(L), "news")


def caption(kind):
    if kind == "challenger":
        return challenger_caption()
    D = data()
    L = []
    if kind == "titles":
        L.append("2026 in review 🎾 The players who won the most titles this season.")
        for lg in ("atp", "wta"):
            rows = D["titles"].get(lg) or []
            if rows:
                L.append(f"{lg.upper()}: " + " · ".join(f"{r[0]} ({r[2]})" for r in rows[:3]))
        L.append("Who was your player of the year?")
    elif kind == "first":
        n = sum(len(v) for v in D["first"].values())
        allf = [p for v in D["first"].values() for p in v if p[2]]
        y = min(allf, key=lambda p: p[2]) if allf else None
        L.append(f"2026 in review 🏆 {n} players won their first tour-level title this season.")
        if y:
            L.append(f"The youngest: {y[0]}, at {y[2]}, in {y[3]}.")
        L.append("Whose first title did you enjoy most?")
    elif kind == "top20":
        L.append("2026 in review 📈 New faces in the top 20: inside it now, outside it at the end of 2025.")
        for lg in ("atp", "wta"):
            before = {n for _, n in D["top20_2025"].get(lg) or []}
            new = [f"{n} (#{r})" for r, n in D["top20"].get(lg) or [] if n not in before][:4]
            if new:
                L.append(f"{lg.upper()}: " + " · ".join(new))
        L.append("Who climbs into the top 10 in 2027?")
    elif kind == "nations":
        tally = {}
        for lg in ("atp", "wta"):
            for name, c, n, evs in D["titles"].get(lg) or []:
                if c:
                    tally[c] = tally.get(c, 0) + n
        top = sorted(tally.items(), key=lambda x: -x[1])[:5]
        L.append("2026 in review 🌍 Tour-level singles titles by country, men and women together.")
        L.append(" · ".join(f"{c} {n}" for c, n in top))
        L.append("Players competing without a flag are not counted. Where is your country?")
    elif kind == "youngest":
        L.append("2026 in review ⚡ The youngest tour-level singles champions of the season.")
        for lg in ("atp", "wta"):
            rows = youngest(lg, 3)
            if rows:
                L.append(f"{lg.upper()}: " + " · ".join(f"{r[0]} ({r[2]})" for r in rows))
        L.append("Who will be the breakout star of 2027?")
    else:
        L.append("2026 in review 🔢 The season at a glance: titles, first-time champions, prize money and the No.1s.")
        L.append("Which number surprised you most?")
    L.append("Data: Wikipedia (2026 ATP Tour / 2026 WTA Tour)" + (" · ages: ESPN" if kind == "youngest" else ""))
    L.append("#tennis #beyond100 #2026inreview #atp #wta")
    import captions
    return captions._finish("\n".join(L), "news")


def post(out_dir="out", force_kind=None):
    import datetime as _dt
    import time as _t
    from zoneinfo import ZoneInfo
    import result_card as rc
    now = _dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    kind = force_kind or (PLAN.get(now.date().isoformat()) if now.hour >= 18 else None)
    if not kind:
        return None
    pid = f"news-season-{kind}-2026"
    posts = json.load(open(rc.POSTS_FILE, encoding="utf-8")) if os.path.exists(rc.POSTS_FILE) else {}
    if any(e.get("id") == pid for v in posts.values() for e in v):
        return None
    if kind == "challenger" and not all(ch_rows().get(lg) for lg in ("atp", "wta")):
        print("2026 in review: challenger sem dados ATP ou WTA, fica para a próxima execução.")
        return None
    pdir = os.path.join(out_dir, "post")
    os.makedirs(pdir, exist_ok=True)
    png = os.path.join(pdir, pid + ".png")
    SHOWN.clear()
    CARDS[kind](png)
    open(os.path.splitext(png)[0] + ".txt", "w", encoding="utf-8").write(caption(kind))
    try:
        import captions as _cap
        print("2026 in review: marcados", _cap.tag_players(png, SHOWN))
    except Exception as e:
        print("2026 in review: marcações falharam:", type(e).__name__, e)
    posts.setdefault(_t.strftime("%Y-%m-%d", _t.gmtime()), []).append({"id": pid, "score": 0, "reasons": ["season"], "file": pid + ".png"})
    json.dump(posts, open(rc.POSTS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"2026 in review: {kind} na fila.")
    return png


if __name__ == "__main__":
    if sys.argv[1] == "post":
        post(sys.argv[2] if len(sys.argv) > 2 else "out")
    elif sys.argv[1] == "data":
        for k, v in data().items():
            for lg, rows in v.items():
                print(k, lg, len(rows), rows[:6])
    else:
        CARDS[sys.argv[1]](sys.argv[2])
