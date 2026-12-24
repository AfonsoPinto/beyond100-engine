"""Layout "foto inteira" (estilo aprovado pelo Afonso a 24/12/2026), igual em ténis e padel; só mudam as cores.
A foto ocupa o cartão todo e dissolve-se na cor da marca; título gigante, uma frase a lima, e o resultado ou a tabela em baixo.
Sem recorte do jogador nem IA: serve também para as fotos do Red Bull Content Pool.
Interruptor: LAYOUT=antigo volta aos desenhos anteriores; se um desenho novo falhar, usa-se o antigo (ver liga())."""
import functools
import os
import re

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import modern_cards as mc

W, H, SH, MX = 1080, 1350, 1920, 60
DEEP = {"tennis": (7, 38, 29), "padel": (5, 20, 42)}
SOFT = {"tennis": (180, 204, 193), "padel": (176, 196, 220)}
OFF = {"tennis": (86, 118, 105), "padel": (88, 108, 136)}
CREAM, ACC = (250, 244, 234), (217, 242, 61)
TR = -0.04


def ativo():
    return (os.environ.get("LAYOUT") or "foto").strip().lower() != "antigo"


def liga(novo):
    """Decorador para os desenhos antigos: usa o novo (nome da função neste módulo); se der erro ou None, segue o antigo."""
    def deco(antigo):
        @functools.wraps(antigo)
        def f(*a, **k):
            if ativo():
                try:
                    r = globals()[novo](*a, **k)
                    if r is not None:
                        return r
                except Exception as e:
                    print(f"Layout novo ({novo}) falhou, uso o antigo:", type(e).__name__, e)
            return antigo(*a, **k)
        return f
    return deco


# ---------------------------------------------------------------- texto
def _w(d, t, wt, s, tr=0.0):
    return d.textlength(t, font=mc.F(wt, s)) + tr * s * max(0, len(t) - 1)


def tx(d, x, y, t, wt, s, fill=CREAM, a="l", tr=0.0, maxw=None, mn=14):
    t = str(t)
    s = int(s)
    while maxw and s > mn and _w(d, t, wt, s, tr) > maxw:
        s -= 1
    if maxw and _w(d, t, wt, s, tr) > maxw:                       # nem no tamanho mínimo cabe: corta com reticências
        while len(t) > 2 and _w(d, t + "…", wt, s, tr) > maxw:
            t = t[:-1].rstrip()
        t += "…"
    f, w = mc.F(wt, s), _w(d, t, wt, s, tr)
    x = x if a == "l" else x - w if a == "r" else x - w / 2
    if tr:
        for ch in t:
            d.text((x, y), ch, font=f, fill=fill, anchor="ls")
            x += d.textlength(ch, font=f) + tr * s
    else:
        d.text((x, y), t, font=f, fill=fill, anchor="ls")
    return w, s


def _title_lines(d, t, s, mn):
    """Uma linha se couber com letra grande; senão duas, partidas na vírgula ou a meio."""
    t = " ".join((t or "").split())
    if _w(d, t, "black", mn, TR) <= W - 2 * MX or " " not in t:
        return [t]
    ws = t.split()
    cuts = [i for i in range(1, len(ws)) if ws[i - 1].endswith((",", ":"))] or range(1, len(ws))
    i = min(cuts, key=lambda i: max(_w(d, " ".join(ws[:i]), "black", 100, TR), _w(d, " ".join(ws[i:]), "black", 100, TR)))
    return [" ".join(ws[:i]), " ".join(ws[i:])]


def titulo(d, base, t, s=200, mn=108, s2=104, two_acc=True):
    """Título com a última linha assente em base. Devolve o topo do bloco."""
    ls = _title_lines(d, t, s, mn)
    if len(ls) == 1:
        _, z = tx(d, MX - 4, base, ls[0], "black", s, tr=TR, maxw=W - 2 * MX, mn=40)
        return base - z * 0.8
    z = s2
    while z > 40 and max(_w(d, l, "black", z, TR) for l in ls) > W - 2 * MX:
        z -= 1
    tx(d, MX - 3, base - z * 0.98, ls[0], "black", z, tr=TR)
    tx(d, MX - 3, base, ls[1], "black", z, ACC if two_acc else CREAM, tr=TR)
    return base - z * 1.8


def _desce(t):
    return any(c in (t or "") for c in "gjpqy,")


# ---------------------------------------------------------------- fundo
def _foto(fp, size, cy=0.18):
    im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB")
    return ImageOps.fit(im, size, Image.LANCZOS, centering=(0.5, cy))


def _y(h):
    return np.repeat(np.arange(h, dtype=np.float32)[:, None], W, 1)


def fundo(sport, img, y0, y1, h=H, forca=0.97, cima=0.5):
    """Dissolve a foto na cor da marca entre y0 e y1; em cima só o suficiente para se ler a marca."""
    a, deep, y = np.asarray(img, np.float32), np.array(DEEP[sport], np.float32), _y(h)
    off = 0 if h == H else 200
    t = (np.clip(1 - (y - off) / 240, 0, 1) * cima)[..., None]
    a = a * (1 - t) + deep * t
    m = (np.clip((y - y0) / max(1, y1 - y0), 0, 1) ** 1.15 * forca)[..., None]
    im = Image.fromarray(np.clip(a * (1 - m) + deep * m, 0, 255).astype(np.uint8))
    return im, ImageDraw.Draw(im)


def dividida(p1, p2, size, lean=50):
    """Duas fotos separadas por uma linha lima inclinada; cada uma ocupa a sua metade (a cara fica ao centro dela)."""
    w, h = size
    half = w // 2 + lean
    a, b = _foto(p1, (half, h)), _foto(p2, (half, h))
    im = Image.new("RGB", size)
    im.paste(b, (w - half, 0))
    mk = Image.new("L", (half, h), 0)
    ImageDraw.Draw(mk).polygon([(0, 0), (w // 2 + lean, 0), (w // 2 - lean, h), (0, h)], fill=255)
    im.paste(a, (0, 0), mk)
    ImageDraw.Draw(im).line([(w // 2 + lean, 0), (w // 2 - lean, h)], fill=ACC, width=7)
    return im


def _bonito(t):
    """'CHALLENGER 125' -> 'Challenger 125'; as siglas (ATP, WTA, ITF, FIP) ficam."""
    t = " ".join(re.sub(r"\s*\([^)]*\)", "", t or "").split())
    if t.isupper():
        t = " ".join(w if w in ("ATP", "WTA", "ITF", "FIP", "US", "UTC", "P1", "P2", "ATP/WTA") or re.search(r"\d", w) else w.capitalize() for w in t.split(" "))
    return t


def _onde(level, tournament):
    """"WTA 125" + "Limoges" -> "WTA 125 Limoges"; "P1" + "Dubai P1 2026" -> "Dubai P1 2026"."""
    a, b = _bonito(level), _bonito(tournament)
    return b if a and a.lower() in b.lower() else " ".join(x for x in (a, b) if x)


def _frase(t):
    """Etiqueta em frase: "RACE TO THE FINALS" -> "Race to the finals"; siglas ficam."""
    t = _bonito(t)
    ws = t.split()
    return " ".join(w if i == 0 or w.isupper() or re.search(r"\d", w) else w.lower() for i, w in enumerate(ws))


def topo(d, sport, tag, h=H):
    y = 76 if h == H else 276
    tx(d, MX, y, mc.PALETTE[sport]["brand"], "black", 32)
    if tag:
        tx(d, W - MX, y, _bonito(tag), "bold", 29, a="r", maxw=620)


def pe(d, sport, credit, h=H):
    y = 1318 if h == H else 1655
    tx(d, MX, y, mc.PALETTE[sport]["follow"], "med", 21, SOFT[sport])
    credit = " ".join((credit or "").split())
    if credit and _w(d, credit, "med", 15) > 680 and h == SH:       # story com muitas fotos: créditos em linhas próprias
        for i, l in enumerate(_quebra(d, credit, "med", 18, W - 2 * MX)[:3]):
            tx(d, MX, y + 32 + i * 24, l, "med", 18, SOFT[sport])
    elif credit:
        tx(d, W - MX, y, credit, "med", 20, SOFT[sport], "r", maxw=680, mn=11)


def _lado(ps):
    return ps[0]["name"] if len(ps) == 1 else " / ".join(p.get("short") or p["name"].split()[-1] for p in ps)


DUPLOS = {"pablo", "manuel", "carlos", "maria", "martin", "ignacio", "cruz", "luis", "jose", "pedro", "sebastian", "agustin", "bautista"}


def _apelido(n):
    p = (n or "").split()
    if len(p) > 2 and p[1].lower() in DUPLOS:                       # "Juan Pablo Ficovich" -> "Ficovich"
        return " ".join(p[2:])
    return " ".join(p[1:]) if len(p) > 1 else (n or "")


def _rk(ps):
    r = [f"No. {p['rank']}" for p in ps if p.get("rank")]
    return " and ".join(dict.fromkeys(r)) if r else ""


def placar(d, sport, y, win, los, sets, size=112, gap=104):
    n = len(sets)
    step = 124 if n <= 3 else 112
    for j, nm in enumerate((win, los)):
        yy = y + j * gap
        tx(d, MX, yy - size * 0.14, nm, "bold", 50, CREAM if j == 0 else SOFT[sport], maxw=W - 2 * MX - n * step - 24, mn=24)
        for i, s in enumerate(sets):
            v, o = (s[0], s[1]) if j == 0 else (s[1], s[0])
            big = size if v < 10 else int(size * 0.72)
            tx(d, W - MX - (n - 1 - i) * step - step * 0.30, yy, v, "black", big, (ACC if j == 0 else CREAM) if v > o else OFF[sport], "c")


# ---------------------------------------------------------------- resultados (ténis e padel)
def _resultado(d_, out, tit, sub):
    sp = d_.get("sport", "tennis")
    im, d = fundo(sp, _foto(d_["photo"], (W, H)), 600, 965)
    topo(d, sp, _onde(d_.get("level"), d_.get("tournament")))
    two = len(_title_lines(d, tit, 200, 108)) == 2
    titulo(d, 978, tit, s=196)
    tx(d, MX, 978 + (62 if two or not _desce(tit) else 82), sub, "bold", 38, CREAM if two else ACC, maxw=W - 2 * MX, mn=22)
    placar(d, sp, 1172, *_nomes(d_), d_["sets"])
    pe(d, sp, d_.get("credit"))
    im.save(out, quality=94)
    return out


def _nomes(d_):
    f = lambda ps: _apelido(ps[0]["name"]) if len(ps) == 1 else _lado(ps)
    return f(d_["winners"]), f(d_["losers"])


def _contexto(d_):
    return ", ".join(x for x in [_bonito(d_.get("round")), _bonito(d_.get("date"))] if x)


def result_c(d_, out):
    """Resultado normal: a frase do jogo é o título; sem frase, é quem ganhou."""
    w, _ = _nomes(d_)
    line = (d_.get("line") or "").strip().rstrip(".")
    rk = _rk(d_["winners"])
    sub = ", ".join(x for x in [_lado(d_["winners"]) if line else rk, _contexto(d_)] if x)
    return _resultado(d_, out, line or w, sub)


def result_a(d_, out):
    """Surpresa: os dois rankings são o título ("309 beats 72"). Sem rankings (ou resultado normal): o apelido."""
    w, l = d_["winners"], d_["losers"]
    up = "UPSET" in (d_.get("kicker") or "").upper()
    if up and len(w) == 1 and w[0].get("rank") and l[0].get("rank"):
        return _resultado(d_, out, f"{w[0]['rank']} beats {l[0]['rank']}",
                          f"{_apelido(w[0]['name'])}, No. {w[0]['rank']}, takes out {_apelido(l[0]['name'])}, No. {l[0]['rank']}")
    nw, _ = _nomes(d_)
    sub = (d_.get("line") or "").strip().rstrip(".") or ", ".join(x for x in [_rk(w), _contexto(d_)] if x)
    return _resultado(d_, out, nw, sub)


def result_b(d_, out):
    """Campeões e primeiros títulos: a palavra manda. Como variante de um resultado normal: o apelido e quem perdeu."""
    k = (d_.get("kicker") or "").upper()
    if "CHAMPION" in k or "TITLE" in k:
        t = "First title" if "FIRST" in k else "Champion" if len(d_["winners"]) == 1 else "Champions"
        ln = (d_.get("line") or "").rstrip(".")
        ln = ln[:1].lower() + ln[1:] if ln and not ln.startswith(("No.", "At")) and ln.split()[0] not in _lado(d_["winners"]) else ln
        sub = ", ".join(x for x in [_lado(d_["winners"]), ln] if x)
        return _resultado(d_, out, t, sub)
    w, l = _nomes(d_)
    return _resultado(d_, out, w, ", ".join(x for x in [f"Beat {l}", _contexto(d_)] if x))


def match(d, out):
    """Cartões de resultado de ténis em photo_cards (capa de revista, painel lateral de títulos)."""
    import photo_cards
    if not (d.get("winner") or {}).get("photo"):
        return None
    m = photo_cards._modern_dict(d)
    return (result_b if "TITLE" in m["kicker"] or "CHAMPION" in m["kicker"] else result_a if "UPSET" in m["kicker"] else result_c)(m, out)


def champion(d_, out):
    x = {"sport": d_.get("sport", "tennis"), "kicker": "CHAMPION", "level": d_.get("level"), "tournament": d_.get("tournament"), "date": d_.get("date"),
         "winners": [{"name": d_["name"], "rank": d_.get("rank")}], "losers": [{"name": d_["final"].get("opp") or "", "rank": d_["final"].get("opp_rank")}],
         "sets": d_["final"]["sets"], "photo": d_["photo"], "credit": d_.get("credit"), "line": f"No. {d_['rank']}" if d_.get("rank") else ""}
    return result_b(x, out)


# ---------------------------------------------------------------- listas
def _tabela(d, sport, y, cols, pitch, n=36):
    ln = tuple(v + 28 for v in DEEP[sport])
    for x0, x1, rs in cols:
        nw = max([_w(d, str(r[0]), "black", n) for r in rs] + [0]) + 24
        for i, (left, name, right) in enumerate(rs):
            yy = y + i * pitch
            if i:
                d.line([(x0, yy - pitch * 0.66), (x1, yy - pitch * 0.66)], fill=ln, width=2)
            c = ACC if i == 0 else CREAM
            half = (x1 - x0) * (0.42 if x1 - x0 < 600 else 0.45)
            rw = tx(d, x1, yy, right, "bold", n - 5, ACC if i == 0 else SOFT[sport], "r", maxw=half, mn=17)[0] if right else 0
            tx(d, x0, yy, left, "black", n, c)
            sp_, nm = x1 - x0 - nw - rw - 18, str(name)
            if _w(d, nm, "bold", n) > sp_ and len(nm.split()) > 1 and "/" not in nm:      # antes de encolher: "A. Shevchenko"
                nm = f"{nm[0]}. {_apelido(nm)}"
                if _w(d, nm, "bold", int(n * 0.8)) > sp_ and len(nm.split()) > 2:
                    nm = " ".join(nm.split()[:2])
            tx(d, x0 + nw, yy, nm, "bold", n, CREAM, maxw=sp_, mn=20)


def _cartao_lista(sport, photo, tag, tit, sub, cols, labels, credit, out, foot=None):
    """cols = [linhas] ou [linhas, linhas]; linha = (esq, nome, dir)."""
    cols = [c for c in cols if c]
    nmax = max(len(c) for c in cols)
    pitch = {1: 100, 2: 100, 3: 100, 4: 94, 5: 80, 6: 68, 7: 60, 8: 54}.get(nmax, 47)
    top = 1262 - (nmax - 1) * pitch - (32 if foot else 0)
    lab = 56 if len(cols) == 2 and any(labels or []) else 0
    base = top - 78 - lab - (56 if sub else 0)
    im, d = fundo(sport, _foto(photo, (W, H), 0.12), max(90, base - 430), base - 20)
    topo(d, sport, tag)
    titulo(d, base - (14 if _desce(tit) else 0), tit, s=112, mn=66, s2=78, two_acc=False)
    if sub:
        tx(d, MX, base + 50, sub, "bold", 36, ACC, maxw=W - 2 * MX, mn=20)
    xs = [(MX, W - MX)] if len(cols) == 1 else [(MX, W // 2 - 22), (W // 2 + 22, W - MX)]
    if lab:
        for (x0, _), l in zip(xs, labels):
            tx(d, x0, top - 62, _bonito(l).replace(" · ", ", "), "bold", 25, SOFT[sport])
    _tabela(d, sport, top, [(a, b, c) for (a, b), c in zip(xs, cols)], pitch, 36 if nmax <= 6 else 31)
    if foot:
        tx(d, MX, 1280, foot, "med", 22, SOFT[sport], maxw=W - 2 * MX)
    pe(d, sport, credit)
    im.save(out, quality=94)
    return out


def _credito(cr):
    import photo_cards
    cr = [c for c in cr or [] if c]
    return photo_cards.credit_join(*cr) if cr else None


def lista(d_, out):
    secs = [s for s in d_["sections"] if s.get("hero")][:2]
    photo = next((s["hero"].get("photo") for s in secs if s["hero"].get("photo")), None)
    if not photo:
        return None                                                  # regra: nada sai sem foto do jogador (decide o desenho antigo)
    cols = []
    for s in secs:
        h = s["hero"]
        mv = h.get("move")
        big = re.sub(r"^No\.?\s*", "", str(h.get("big") or ""))
        # a coluna da esquerda tem de ser a mesma coisa em todas as linhas: posição, ou lugares ganhos (▲) quando as linhas os trazem
        subida = any(str(r[0]).startswith("▲") for r in s.get("rows") or [])
        left = f"+{mv}" if subida and mv else big
        right = f"No. {big}" if subida else re.sub(r"\s*behind No\.? 100$", "", h.get("sub") or "")
        m = re.match(r"^(\d+)\s*pts?$", right)
        right = f"−{m.group(1)} pts" if m else right
        rs = [(left, h["name"], right)]
        for a, n_, r_ in (s.get("rows") or [])[:5 if len(secs) == 1 else 3]:
            r_ = re.sub(r"^No\. \d+ → (\d+)$", r"No. \1", str(r_)) if subida else str(r_)
            rs.append((str(a).replace("▲", "+"), n_, r_))
        cols.append(rs)
    tag = d_.get("date") or d_.get("kicker")
    return _cartao_lista(d_.get("sport", "tennis"), photo, tag, d_["title"], d_.get("sub"), cols, [s.get("label") for s in secs], _credito(d_.get("credits")), out, d_.get("foot"))


def feature(d, out, theme="tennis"):
    """feature_card (Race, New pair, antevisão de torneio, Road do padel...): a foto do jogador manda; a da cidade só se não houver."""
    phs = [p for p in d.get("photos") or [] if p and p.get("path")]
    if not phs:
        return None
    junta = lambda r: (r.get("left") or "", r.get("name") or "", str(r.get("right") or r.get("sub") or ""))
    cols, labels = [], []
    if d.get("cols"):
        for lab, rs in d["cols"]:
            if rs:
                cols.append([junta(r) for r in rs][:8])
                labels.append(lab)
    else:
        cur = []
        for r in d.get("rows") or []:
            if r.get("section"):
                if cur:
                    cols.append(cur)
                cur, _ = [], labels.append(r["section"])
            else:
                cur.append(junta(r))
        if cur:
            cols.append(cur[:10])
    if not cols or len(cols) > 2:
        return None
    tags = [t for t in d.get("tags") or [] if t]
    return _cartao_lista(theme, phs[0]["path"], ", ".join(_frase(t) for t in tags[:2]), d.get("title") or "", (d.get("subtitle") or d.get("section") or "").replace(" · ", ", "),
                         cols, labels, _credito([p.get("credit") for p in phs[:1]]), out, d.get("foot"))


def top10(d, out, theme="padel"):
    rows = [(r["left"], r["name"], r["points"]) for r in d["rows"]]
    im, dr = fundo(theme, _foto(d["photo"], (W, H), 0.05), 330, 700)
    topo(dr, theme, " ".join(_bonito(t) for t in (d.get("tags") or [])[1:]) or "Top 10")
    titulo(dr, 706, "New in the top 10", s=112, mn=66)
    tx(dr, MX, 772, d.get("subtitle") or "", "bold", 36, ACC, maxw=W - 2 * MX)
    for i, r in enumerate(d["rows"][:10]):
        y, c = 836 + i * 45, ACC if r.get("hot") else CREAM
        tx(dr, MX, y, r["left"], "black", 33, c)
        tx(dr, MX + 80, y, r["name"], "bold", 33, c, maxw=620)
        tx(dr, W - MX, y, r["points"], "bold", 30, c if r.get("hot") else SOFT[theme], "r")
    if d.get("foot"):
        tx(dr, MX, 1282, d["foot"], "med", 21, SOFT[theme], maxw=W - 2 * MX)
    pe(dr, theme, d.get("credit"))
    im.save(out, quality=94)
    return out


# ---------------------------------------------------------------- antevisões e campeões de padel
def _antevisao(sport, p1, p2, tag, n1, s1, n2, s2, quando, sub, credit, out):
    im, d = fundo(sport, dividida(p1, p2, (W, H)), 690, 1000)
    topo(d, sport, tag)
    z = 92
    while z > 34 and max(_w(d, n, "black", z, TR) for n in (n1, n2)) > (W - 2 * MX) / 2 - 16:
        z -= 1
    tx(d, MX, 1070 - z * 0.98, s1, "bold", 33, SOFT[sport], maxw=460)
    tx(d, W - MX, 1070 - z * 0.98, s2, "bold", 33, SOFT[sport], "r", maxw=460)
    tx(d, MX - 2, 1070, n1, "black", z, tr=TR)
    tx(d, W - MX, 1070, n2, "black", z, a="r", tr=TR)
    tx(d, W / 2, 1198, quando, "black", 72, ACC, "c", tr=-0.03, maxw=W - 2 * MX, mn=30)
    tx(d, W / 2, 1252, sub, "bold", 34, CREAM, "c", maxw=W - 2 * MX)
    pe(d, sport, credit)
    im.save(out, quality=95)
    return out


def preview(d, out):
    a, b = d["p1"], d["p2"]
    if not (a.get("photo") and b.get("photo")):
        return None
    r = lambda p: f"No. {p['rank']}" if isinstance(p.get("rank"), int) and p["rank"] > 0 else ""
    h = d.get("h2h")
    sub = f"Head to head {h['p1_wins']}-{h['p2_wins']}" if h else "Who takes it?"
    tag = _onde(d.get("level"), d.get("tournament")) + " " + _bonito(d.get("round") or "final").lower()
    return _antevisao("tennis", a["photo"], b["photo"], tag, _apelido(a["name"]), r(a), _apelido(b["name"]), r(b),
                      _bonito((d.get("when") or "").replace(" · ", ", ")), sub, _credito([a.get("credit"), b.get("credit")]), out)


def padel_preview(d, out):
    phs = d.get("photos") or []
    if len(phs) < 2 or not all(p and p.get("path") for p in phs[:2]):
        return None
    from padel.cards import _sur
    rk, teams = d.get("ranks") or {}, d.get("teams") or [None, None]
    nome = lambda pr: " / ".join(_sur(p) for p in pr)
    def sub(i, pr):
        r = [f"No. {rk[str(p.get('id'))]}" for p in pr if rk.get(str(p.get("id")))]
        return teams[i] or " and ".join(dict.fromkeys(r))
    a, b = d["pairs"][:2]
    return _antevisao("padel", phs[0]["path"], phs[1]["path"], " ".join(x for x in [_bonito(d.get("tournament")), "final"] if x), nome(a), sub(0, a), nome(b), sub(1, b),
                      _bonito((d.get("when") or "").replace(" · ", ", ")), "Who takes it?", _credito([p.get("credit") for p in phs[:2]]), out)


def padel_champions(d, out):
    from padel.cards import _sur
    fins = d["finals"][:2]
    ph = [f["photo"] for f in fins if (f.get("photo") or {}).get("path")]
    if not ph:
        return None
    foto = dividida(ph[0]["path"], ph[1]["path"], (W, H)) if len(ph) == 2 and len(fins) == 2 else _foto(ph[0]["path"], (W, H))
    two = len(fins) == 2
    base = 830 if two else 978
    im, d_ = fundo("padel", foto, base - 380, base - 10)
    topo(d_, "padel", _bonito(d.get("level")))
    titulo(d_, base, "Champions", s=190)
    tx(d_, MX, base + 80, ", ".join(x for x in [_bonito(d.get("tournament")), _bonito(d.get("date"))] if x), "bold", 36, ACC, maxw=W - 2 * MX)
    num = lambda v: int(str(v).split("(")[0] or 0)
    for i, f in enumerate(fins):
        placar(d_, "padel", 1010 + i * 190 if two else 1172, " / ".join(_sur(p) for p in f["winners"]), " / ".join(_sur(p) for p in f["losers"]),
               [(num(a), num(b)) for a, b in f["sets"]], size=84 if two else 112, gap=80 if two else 104)
    pe(d_, "padel", _credito([p.get("credit") for p in ph]))
    im.save(out, quality=95)
    return out


# ---------------------------------------------------------------- notícias
def _quebra(d, t, wt, s, w):
    ls, cur = [], ""
    for p in (t or "").split():
        if cur and _w(d, cur + " " + p, wt, s) > w:
            ls.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    return ls + ([cur] if cur else [])


def _noticia(data, out, h):
    if not (data.get("photo") and os.path.exists(data["photo"])):
        return None
    import news_card
    sp = "padel" if "PADEL" in (getattr(news_card, "WORD", "") or "").upper() else "tennis"
    im0 = _foto(data["photo"], (W, h))
    d = ImageDraw.Draw(im0)
    z = 84
    while z > 46 and len(_quebra(d, data["headline"], "black", z, W - 2 * MX)) > 3:
        z -= 2
    hl = _quebra(d, data["headline"], "black", z, W - 2 * MX)
    sm = _quebra(d, data.get("summary") or "", "semi", 32, W - 2 * MX)
    if len(sm) > 4:                                                  # corta no fim de uma frase; nunca a meio
        fr, sm = re.split(r"(?<=[.!?])\s+", data["summary"].strip()), []
        for k in range(len(fr), 0, -1):
            sm = _quebra(d, " ".join(fr[:k]), "semi", 32, W - 2 * MX)
            if len(sm) <= 4:
                break
        if len(sm) > 4:
            sm = []
    fim = 1262 if h == H else 1590
    y = fim - (44 if data.get("source") else 0) - len(sm) * 42 - 24 - (len(hl) - 1) * z
    im, d = fundo(sp, im0, y - z - 330, y - z * 0.2, h)
    topo(d, sp, data.get("badge") or "News", h)
    for i, l in enumerate(hl):
        tx(d, MX - 3, y + i * z, l, "black", z, tr=-0.02)
    y += (len(hl) - 1) * z + 62
    for l in sm:
        tx(d, MX, y, l, "semi", 32, SOFT[sp])
        y += 42
    if data.get("source"):
        tx(d, MX, y + 8, "Source: " + data["source"], "bold", 28, ACC, maxw=W - 2 * MX)
    pe(d, sp, data.get("photo_credit"), h)
    im.save(out, quality=95)
    return out


def news(data, out):
    return _noticia(data, out, H)


def news_story(data, out):
    return _noticia(data, out, SH)


# ---------------------------------------------------------------- stories (stories_design): devolvem (imagem, tags)
def _sd():
    import stories_design as sd
    return sd, sd._SPORT


def st_champion(c):
    if not c.get("photo"):
        return None
    sd, sp = _sd()
    im, d = fundo(sp, _foto(c["photo"], (W, SH)), 860, 1270, SH)
    topo(d, sp, _onde(c.get("level"), c.get("tournament")), SH)
    nome, opp = (c["name"] if "/" in c["name"] else _apelido(c["name"])), c.get("opp") or ""
    t = (c.get("title") or "CHAMPION").upper()
    up = "UPSET" in t
    if up and c.get("rank") and c.get("opp_rank") and "/" not in c["name"]:
        tit, sub = f"{c['rank']} beats {c['opp_rank']}", f"{nome}, No. {c['rank']}, takes out {_apelido(opp)}, No. {c['opp_rank']}"
    else:
        tit = "Champions" if "/" in c["name"] and t.startswith("CHAMPION") else _bonito(t)
        sub = ", ".join(x for x in [c["name"], c.get("handle") or ""] if x)
    titulo(d, 1290, tit, s=205)
    tx(d, MX, 1290 + (86 if _desce(tit) else 66), sub, "bold", 40, ACC, maxw=W - 2 * MX, mn=24)
    placar(d, sp, 1502, nome, opp if "/" in opp else _apelido(opp), c["sets"], size=122, gap=112)
    pe(d, sp, c.get("credit"), SH)
    return im, sd._tag(c.get("handle"), W / 2, 700)


def st_results(day_label, rows):
    if not rows or not rows[0].get("photo"):
        return None
    sd, sp = _sd()
    rows = rows[:4]
    top = 1560 - (len(rows) - 1) * 116
    base = top - 172
    im, d = fundo(sp, _foto(rows[0]["photo"], (W, SH), 0.14), base - 400, base + 10, SH)
    topo(d, sp, day_label, SH)
    titulo(d, base, "Results", s=190)
    hn = rows[0]["name"] if "/" in rows[0]["name"] else _apelido(rows[0]["name"])
    tx(d, MX, base + 62, f"{hn}: {_bonito(rows[0].get('label')).replace(' · ', ', ')}", "bold", 38, ACC, maxw=W - 2 * MX, mn=22)
    tags = sd._tag(rows[0].get("handle"), W / 2, 560)
    for i, r in enumerate(rows):
        y = top + i * 116
        if i:
            d.line([(MX, y - 76), (W - MX, y - 76)], fill=tuple(v + 28 for v in DEEP[sp]), width=2)
        sc = "   ".join(f"{a}-{b}" for a, b in r["sets"])
        rw = tx(d, W - MX, y + 4, sc, "black", 46, ACC if i == 0 else CREAM, "r", maxw=440)[0]
        f = lambda n: n if "/" in (n or "") else _apelido(n)
        tx(d, MX, y - 8, f(r["name"]), "black", 48, ACC if i == 0 else CREAM, maxw=W - 2 * MX - rw - 30)
        tx(d, MX, y + 28, ", ".join(x for x in [f"beat {f(r.get('opp') or '')}", _bonito(r.get("label")).split(" · ")[1] if i and " · " in (r.get("label") or "") else ""] if x),
           "med", 27, SOFT[sp], maxw=W - 2 * MX - rw - 30, mn=18)
        if i:
            tags += sd._tag(r.get("handle"), 260, y - 10)
    cr = _credito([rows[0].get("credit")])
    pe(d, sp, cr, SH)
    return im, tags


def st_watch(day_label, matches):
    ms = matches[:3]
    if not ms or not all(m[s].get("photo") for m in ms for s in ("a", "b")):
        return None
    sd, sp = _sd()
    im = Image.new("RGB", (W, SH), DEEP[sp])
    bh, top = {1: 1180, 2: 640, 3: 424}[len(ms)], 300
    for i, m in enumerate(ms):
        p = np.asarray(dividida(m["a"]["photo"], m["b"]["photo"], (W, bh), 34), np.float32)
        t = (np.clip((np.repeat(np.arange(bh, dtype=np.float32)[:, None], W, 1) - bh * 0.42) / (bh * 0.5), 0, 1) * 0.94)[..., None]
        im.paste(Image.fromarray((p * (1 - t) + np.array(DEEP[sp], np.float32) * t).astype(np.uint8)), (0, top + i * (bh + 12)))
    d = ImageDraw.Draw(im)
    tx(d, MX - 2, 262, "On court today", "black", 66, tr=-0.03)
    tx(d, W - MX, 262, f"{_bonito(day_label)}, UTC", "bold", 29, ACC, "r")
    tags = []
    for i, m in enumerate(ms):
        y0 = top + i * (bh + 12)
        y = y0 + bh - 54
        tx(d, W / 2, y, m.get("time") or "TBC", "black", 88, ACC, "c", tr=-0.03)
        tx(d, W / 2, y + 38, _bonito(m.get("label")).replace(" · ", ", "), "med", 24, SOFT[sp], "c", maxw=W - 2 * MX)
        for s, x, a in (("a", MX, "l"), ("b", W - MX, "r")):
            n = m[s]["name"]
            if "/" in n:
                p1, p2 = [v.strip() for v in n.split("/", 1)]
                tx(d, x, y - 42, p1, "bold", 38, CREAM, a, maxw=310)
                tx(d, x, y - 2, p2, "bold", 38, CREAM, a, maxw=310)
            else:
                tx(d, x, y - 4, _apelido(n), "bold", 42, CREAM, a, maxw=310)
            tags += sd._tag(m[s].get("handle"), W * (0.25 if s == "a" else 0.75), y0 + bh * 0.35)
    pe(d, sp, _credito([m[s].get("credit") for m in ms for s in ("a", "b")]), SH)
    return im, tags


def st_spotlight(c):
    sd, sp = _sd()
    im, d = fundo(sp, _foto(c["photo"], (W, SH), 0.2), 940, 1340, SH)
    topo(d, sp, f"Spotlight {c.get('n') or 1:02d}", SH)
    ap = _apelido(c["name"])
    base = 1370
    topo_t = titulo(d, base, ap, s=230, two_acc=False)
    tx(d, MX, topo_t - 14, c["name"].split()[0], "bold", 52)
    y = base + (96 if _desce(ap) else 70)
    tx(d, MX, y, ", ".join(x for x in [f"No. {c['rank']} in the world" if c.get("rank") else "", c.get("handle") or ""] if x), "bold", 40, ACC, maxw=W - 2 * MX)
    if c.get("last"):
        tx(d, MX, y + 62, f"Last win: {c['last']['sets']}" + (f", {_bonito(c['last'].get('tournament'))}" if c["last"].get("tournament") else ""), "med", 34, SOFT[sp], maxw=W - 2 * MX)
    pe(d, sp, c.get("credit"), SH)
    return im, sd._tag(c.get("handle"), W / 2, 600)


# ---------------------------------------------------------------- frase da reviravolta
def sets_abaixo(sets):
    """Sets de desvantagem que o vencedor chegou a ter (1 ou 2), a partir de [(vencedor, vencido)]."""
    dif = pior = 0
    for a, b in sets or []:
        dif += 1 if a > b else -1
        pior = min(pior, dif)
    return -pior


def corrige_reviravolta(t, sets):
    """'Down a set, still won it' num jogo em que perdia por dois sets passa a 'Two sets down, still won it'."""
    if not t or sets_abaixo(sets) < 2:
        return t
    t = re.sub(r"\b(down (?:a|one) set|(?:a|one) set down)\b", lambda m: "Two sets down" if m.group(0)[0].isupper() else "two sets down", t, flags=re.I)
    return t.replace("wins in three", "wins in five")
