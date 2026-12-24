"""Três layouts dos posts e das stories (aprovados pelo Afonso a 24/12/2026), iguais em ténis e padel; só mudam as cores:
  A "o placar manda": a foto dissolve-se na cor da marca e o número da história fica gigante, em baixo à direita
  B "o corte": linha lima em diagonal; a foto continua, escurecida, por baixo do número
  C "a coluna": jogador à direita; a história lê-se de cima para baixo à esquerda
Regras: nada fica atrás do jogador; saem à vez, sem repetir o mesmo em dois posts seguidos (proximo()).
Cada cartão é gravado em A e, ao lado, em B e C (<nome>.LB.jpg, <nome>.LC.jpg) quando a foto serve; o publisher escolhe na hora.
Enquadramento: só se procura ONDE está a cara (nunca quem é). Fotos do Red Bull Content Pool nunca são analisadas: corte ao centro.
Entram em vigor a 01/01/2027 (ESTREIA). LAYOUT=antigo volta aos desenhos anteriores; se um desenho novo falhar, usa-se o antigo (ver liga())."""
import functools
import json
import os
import re
import unicodedata

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import modern_cards as mc
from layouts import ESTILOS, irmao

W, H, SH, MX = 1080, 1350, 1920, 54
DEEP = {"tennis": (7, 38, 29), "padel": (5, 20, 42)}
SOFT = {"tennis": (168, 192, 182), "padel": (166, 186, 212)}
OFF = {"tennis": (70, 104, 91), "padel": (66, 88, 118)}
CREAM, ACC = (250, 244, 234), (217, 242, 61)
TR = -0.03
SAIDA = {"recordes": 2, "numeros_ano": 0}                             # posição do ficheiro de saída nos argumentos (por omissão, o 2.º)


class Fora(Exception):
    """A foto não serve para este layout (o cartão sai nos outros)."""


ESTREIA = "2027-01-01"                                                 # Afonso, 24/12/2026: só entra em vigor no primeiro dia do ano (hora de Lisboa)


def ativo():
    """LAYOUT=antigo volta atrás; LAYOUT=novo liga já (testes); sem nada, liga sozinho no dia da estreia."""
    v = (os.environ.get("LAYOUT") or "").strip().lower()
    if v in ("antigo", "novo"):
        return v == "novo"
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Europe/Lisbon")).date().isoformat() >= ESTREIA


def liga(novo):
    """Decorador para os desenhos antigos. Posts: grava o layout A em `out` e B e C ao lado. Se o A falhar, segue o desenho antigo."""
    def deco(antigo):
        @functools.wraps(antigo)
        def f(*a, **k):
            if not ativo():
                return antigo(*a, **k)
            fn = globals()[novo]
            if novo.startswith("st_"):
                try:
                    r = _story(fn, *a, **k)
                    if r is not None:
                        return r
                except Exception as e:
                    print(f"Layout novo ({novo}) falhou, uso o antigo:", type(e).__name__, e)
                return antigo(*a, **k)
            i = SAIDA.get(novo, 1)
            out, resto = a[i], a[:i] + a[i + 1:]
            feito = False
            for e in ESTILOS:
                alvo = irmao(out, e)
                if e != "A" and os.path.exists(alvo):
                    os.remove(alvo)
                if e != "A" and not feito:
                    continue
                try:
                    im = fn(e, *resto, **k)
                    if im is None:
                        continue
                    im.convert("RGB").save(alvo, quality=94)
                    feito = feito or e == "A"
                except Fora as x:
                    print(f"Layout {e} ({novo}): {x}.")
                except Exception as x:
                    print(f"Layout {e} ({novo}) falhou:", type(x).__name__, x)
            return out if feito else antigo(*a, **k)
        return f
    return deco


FILAS = {"tennis": "stories.json", "padel": os.path.join("padel", "data", "stories.json")}
_ult = {}                                                              # layout da última story desenhada, por conta


def ultimo_story(sport):
    return _ult.get(sport)


def pos_watch(sport, n):
    """Onde marcar os jogadores na story dos jogos do dia, conforme o layout que saiu: [(x, y)] por lado."""
    e = _ult.get(sport)
    if not ativo() or e not in ESTILOS:
        return None
    bh = {1: 1180, 2: 620, 3: 418}[n]
    topo, passo = {"A": 316, "B": 292, "C": 330}[e], bh + (18 if e != "C" else 26)
    return [(x, (topo + i * passo + bh * 0.4) / SH) for i in range(n) for x in ((0.25, 0.75) if e != "C" else (0.55, 0.87))]


def pos_vencedor(sport):
    return (0.72 if ativo() and _ult.get(sport) == "C" else 0.5, 0.36)


def _story(fn, *a, **k):
    import stories_design as sd
    sp = sd._SPORT
    if sp not in _ult:
        try:
            with open(FILAS[sp], encoding="utf-8") as f:
                _ult[sp] = next((x["layout"] for x in reversed(json.load(f)) if x.get("layout")), None)
        except (OSError, ValueError):
            _ult[sp] = None
    i = (ESTILOS.index(_ult[sp]) + 1) if _ult[sp] in ESTILOS else 0
    for e in (ESTILOS[i:] + ESTILOS[:i]):
        try:
            r = fn(e, sp, *a, **k)
        except Fora as x:
            print(f"Story, layout {e}: {x}.")
            continue
        if r is not None:
            _ult[sp] = e
        return r
    return None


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


def _lado(ps):
    return ps[0]["name"] if len(ps) == 1 else " / ".join(p.get("short") or p["name"].split()[-1] for p in ps)


DUPLOS = set("""pablo manuel carlos maria martin ignacio cruz luis jose pedro sebastian agustin bautista emanuel kent andres alberto antonio francisco javier miguel angel enrique
    felipe gabriel guillermo gonzalo hernan ivan jesus joao jorge julio marcos mateo nicolas rafael ramon ricardo roberto santiago tomas victor gustavo emilio eduardo fernando
    diego david daniel paul pierre philippe victoria sofia isabel julia elena paula alejandro alejandra camila""".split())


def _apelido(n):
    p = (n or "").split()
    if len(p) > 2 and p[1].lower() in DUPLOS:                       # "Juan Pablo Ficovich" -> "Ficovich"
        return " ".join(p[2:])
    return " ".join(p[1:]) if len(p) > 1 else (n or "")


def _rk(ps):
    r = [f"No. {p['rank']}" for p in ps if p.get("rank")]
    return " and ".join(dict.fromkeys(r)) if r else ""


def _contexto(d_):
    return ", ".join(x for x in [_bonito(d_.get("round")), _bonito(d_.get("date"))] if x)


def _credito(cr):
    import photo_cards
    cr = [c for c in cr or [] if c]
    return photo_cards.credit_join(*cr) if cr else None


def _quebra(d, t, wt, s, w):
    ls, cur = [], ""
    for p in (t or "").split():
        if cur and _w(d, cur + " " + p, wt, s) > w:
            ls.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    return ls + ([cur] if cur else [])



# ---------------------------------------------------------------- foto: enquadrar pela cara (posição, nunca identidade)
_MODELO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos", "face_yunet_2023mar.onnx")


def _rbcp(fp, credit=""):
    return "rbcp" in fp.replace("\\", "/").lower().split("/") or "red bull" in (credit or "").lower()


@functools.lru_cache(maxsize=512)
def foco(fp):
    """(x, y, altura) da cara principal em frações da foto, ou None. RBCP: sempre None, sem abrir nada com o detetor."""
    if _rbcp(fp) or not os.path.exists(_MODELO):
        return None
    try:
        import cv2
        try:
            cv2.setLogLevel(2)
        except Exception:
            pass
        im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB")
        best = None
        for lado in (640, 1280):
            k = lado / max(im.size)
            s = im.resize((max(32, round(im.width * k)), max(32, round(im.height * k))), Image.LANCZOS)
            det = cv2.FaceDetectorYN.create(_MODELO, "", s.size, 0.62, 0.3, 50)
            _, fs = det.detect(np.asarray(s)[:, :, ::-1].copy())
            for f in (fs if fs is not None else []):
                x, y, w, h, sc = f[0] / s.width, f[1] / s.height, f[2] / s.width, f[3] / s.height, float(f[-1])
                nota = h * sc * (1 - 0.45 * abs(x + w / 2 - 0.5)) * (1 - 0.25 * max(0, y + h / 2 - 0.45))
                if best is None or nota > best[0]:
                    best = (nota, x + w / 2, y + h / 2, h)
            if best:
                break
        if not best or best[3] < 0.03:
            return None
        _, x, y, h = best
        if h < 0.08:                                                   # cara pequena e desfocada: é alguém do fundo (árbitro, apanha-bolas), não o jogador
            px = h * im.height
            c = im.crop((int(x * im.width - px * 0.4), int(y * im.height - px / 2), int(x * im.width + px * 0.4), int(y * im.height + px / 2))).convert("L").resize((96, 120), Image.LANCZOS)
            c = np.asarray(c, np.float32)
            if cv2.Laplacian((c - c.mean()) / (c.std() + 1e-3), cv2.CV_32F).var() < 0.05:
                return None
        return float(x), float(y), float(h)
    except Exception as e:
        print("Foco da foto falhou (corte ao centro):", type(e).__name__, e)
        return None


@functools.lru_cache(maxsize=8)
def _abre(fp):
    return ImageOps.exif_transpose(Image.open(fp)).convert("RGB")


def foto(fp, w, h, X, Y, alvo, folga=False):
    """Corta a foto para w x h com a cara centrada em (X, Y) e com cerca de `alvo` px de altura.
    Devolve (matriz, margem esquerda sem foto, (x, y, altura) da cara ou None). folga: a foto pode não chegar à margem esquerda (layout C)."""
    im, fo = _abre(fp), foco(fp)
    if not fo:
        return np.asarray(ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.18))), 0, None
    cobre = max(w / im.width, h / im.height)
    minimo = max(h / im.height, w * 0.66 / im.width) if folga else cobre
    s = min(max(alvo / (fo[2] * im.height), minimo), max(minimo, 1.45))
    iw, ih = max(round(im.width * s), 1), max(round(im.height * s), h)
    cx, cy, fh = fo[0] * iw, fo[1] * ih, fo[2] * ih
    oy = int(np.clip(cy - Y, 0, ih - h))
    ox, pad = cx - X, 0
    if iw < w:
        pad = w - iw
        ox = 0
    else:
        ox = min(ox, iw - w)
        if ox < 0:
            pad, ox = (min(int(-ox), int(max(0, X - fh * 1.5))) if folga else 0), 0
    ox = int(ox)
    larg = w - pad
    a = im.resize((iw, ih), Image.LANCZOS).crop((ox, oy, ox + larg, oy + h))
    arr = np.zeros((h, w, 3), np.uint8)
    arr[:, pad:] = np.asarray(a)
    return arr, pad, (cx - ox + pad, cy - oy, fh)


def _yx(h, w=W):
    return np.arange(h, dtype=np.float32)[:, None], np.arange(w, dtype=np.float32)[None]


# ---------------------------------------------------------------- telas
class Tela:
    """Cartão com o fundo já feito. o = deslocamento vertical das stories (zonas do Instagram livres)."""
    def __init__(self, sport, arr, tag, h=H, limpo=False):
        self.sp, self.h, self.o = sport, h, 0 if h == H else 330
        self.im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        self.d = ImageDraw.Draw(self.im)
        self.soft, self.off, self.deep = SOFT[sport], OFF[sport], DEEP[sport]
        if not limpo:
            y = 78 if h == H else 280
            tx(self.d, MX, y, mc.PALETTE[sport]["brand"], "black", 32)
            if tag:
                tx(self.d, W - MX, y, _bonito(tag), "bold", 29, a="r", maxw=640, mn=18)

    def t(self, x, y, t, wt, s, c=CREAM, a="l", tr=0.0, maxw=None, mn=16):
        return tx(self.d, x, y + self.o, t, wt, s, c, a, tr, maxw, mn)

    def linha(self, x0, x1, y):
        self.d.line([(x0, y + self.o), (x1, y + self.o)], fill=tuple(int(a * 0.82 + b * 0.18) for a, b in zip(self.deep, CREAM)), width=2)

    def fim(self, credit, y=None):
        y = y or (1322 + self.o)
        w = tx(self.d, MX, y, mc.PALETTE[self.sp]["follow"], "med", 21, self.soft)[0]
        credit = " ".join((credit or "").split())
        if credit and not re.match(r"(?i)(photos?|fotos?)\b|©", credit):
            credit = "Photo: " + credit
        if credit and _w(self.d, credit, "med", 14) > W - 2 * MX - w - 30 and self.h == SH:
            for i, l in enumerate(_quebra(self.d, credit, "med", 18, W - 2 * MX)[:3]):
                tx(self.d, MX, y + 32 + i * 24, l, "med", 18, self.soft)
        elif credit:
            tx(self.d, W - MX, y, credit, "med", 21, self.soft, "r", maxw=W - 2 * MX - w - 30, mn=11)
        return self.im


def _cima(a, sport, forca, n=210):
    h = a.shape[0]
    y = _yx(h)[0]
    t = (np.clip(1 - (y - (0 if h == H else 190)) / n, 0, 1) * forca)[..., None]
    return a * (1 - t) + np.array(DEEP[sport], np.float32) * t


def telaA(sport, arr, tag, y0, y1, h=H):
    o, y = (0 if h == H else 330), _yx(h)[0]
    a = _cima(arr.astype(np.float32), sport, 0.5)
    m = (np.clip((y - y0 - o) / max(1, y1 - y0), 0, 1) ** 1.1 * 0.975)[..., None]
    return Tela(sport, a * (1 - m) + np.array(DEEP[sport], np.float32) * m, tag, h)


def telaB(sport, arr, tag, yl, sl=0.5, h=H, cara=None):
    """yl = altura da linha na margem esquerda; sobe sl px por cada px para a direita."""
    o = 0 if h == H else 330
    if cara and cara[1] + cara[2] * 0.62 > yl + o - sl * (cara[0] + cara[2] * 0.3):
        raise Fora("a cara ficava por baixo do corte")
    y, x = _yx(h)
    a, e = _cima(arr.astype(np.float32), sport, 0.5), yl + o - sl * x
    m = (np.clip(y - e, 0, 1) * (0.89 + 0.09 * np.clip((y - 1000 - o) / 200, 0, 1)))[..., None]
    g = np.clip(6 - np.abs(y - e) / (1 + sl * sl) ** 0.5, 0, 1)[..., None]
    a = a * (1 - m) + np.array(DEEP[sport], np.float32) * m
    return Tela(sport, a * (1 - g) + np.array(ACC, np.float32) * g, tag, h)


def telaC(sport, arr, pad, tag, h=H, cara=None, f=330):
    """arr = foto com a largura da zona da direita; funde-se na cor da marca do lado esquerdo."""
    o, w = (0 if h == H else 330), arr.shape[1]
    x0 = W - w
    if cara:
        if cara[0] - cara[2] * 0.55 + x0 < 440 or cara[0] + cara[2] * 0.6 > w:
            raise Fora("sem espaço à esquerda da cara")
        f = min(f, max(120, cara[0] - cara[2] * 0.75 - pad))
    y, x = _yx(h, w)
    m = np.clip((x - pad) / f, 0, 1) ** 1.3 * (1 - np.clip((y - 1130 - o) / 170, 0, 1) * 0.92) * (1 - np.clip(1 - (y - (0 if h == H else 190)) / 190, 0, 1) * 0.72)
    a = np.zeros((h, W, 3), np.float32) + np.array(DEEP[sport], np.float32)
    a[:, x0:] = a[:, x0:] * (1 - m[..., None]) + arr.astype(np.float32) * m[..., None]
    return Tela(sport, a, tag, h)


def lado_a_lado(f1, f2, h, Y=300, alvo=185, lean=60, w=W):
    """Duas fotos com a linha lima inclinada ao meio; cada cara fica no centro da sua metade."""
    half = w // 2 + lean
    a, _, c1 = foto(f1, half, h, w // 4 + 10, Y, alvo)
    b, _, c2 = foto(f2, half, h, half - w // 4 - 10, Y, alvo)
    y, x = _yx(h, w)
    e = w / 2 + lean - (y / h) * lean * 2
    m, g = np.clip(x - e, 0, 1)[..., None], np.clip(4 - np.abs(x - e), 0, 1)[..., None]
    A_, B_ = np.zeros((h, w, 3), np.float32), np.zeros((h, w, 3), np.float32)
    A_[:, :half], B_[:, w - half:] = a, b
    baixo = [c for c in (c1, (c2[0] + w - half, c2[1], c2[2]) if c2 else None) if c]
    return (A_ * (1 - m) + B_ * m) * (1 - g) + np.array(ACC, np.float32) * g, baixo


def empilhadas(f1, f2, h, w=780, sl=0.13, Y=250, alvo=185):
    """Duas fotos uma por cima da outra, separadas pela linha lima (layout C)."""
    o = 0 if h == H else 330
    meio = h // 2 + 40
    a, p1, _ = foto(f1, w, meio + 70, 470, Y + (o * 0.6), alvo, True)
    b, p2, _ = foto(f2, w, h - meio + 110, 470, Y - 20, alvo, True)
    y, x = _yx(h, w)
    e = meio + 40 - sl * x
    A_, B_ = np.zeros((h, w, 3), np.float32), np.zeros((h, w, 3), np.float32)
    A_[:a.shape[0]], B_[h - b.shape[0]:] = a, b
    m, g = np.clip(y - e, 0, 1)[..., None], np.clip(4 - np.abs(y - e), 0, 1)[..., None]
    return (A_ * (1 - m) + B_ * m) * (1 - g) + np.array(ACC, np.float32) * g, max(p1, p2)


def fundo(e, sport, fotos, tag, h=H, corte=None, larga=False):
    """Tela do layout e com uma ou duas fotos. corte: (y0, y1) no A ou (yl, inclinação) no B."""
    o = 0 if h == H else 190
    fotos = [f for f in fotos if f][:2]
    if e != "A":
        for f in fotos:
            if _rbcp(f):                                               # sem análise da foto: só onde o corte ao centro chega
                if e == "C" or len(fotos) > 1 or corte[0] - corte[1] * 540 < 700:
                    raise Fora("foto do Red Bull Content Pool, sem enquadramento automático")
            elif not foco(f):
                raise Fora("não encontrei a cara na foto")
    if e == "C":
        if len(fotos) == 2:
            arr, pad = empilhadas(fotos[0], fotos[1], h)
            return telaC(sport, arr, pad, tag, h)
        w = 700 if larga else 780                                      # listas: mais fundo liso por baixo do texto
        arr, pad, c = foto(fotos[0], w, h, w - 300 + (30 if larga else 0), 310 + o, 215, True)
        return telaC(sport, arr, pad, tag, h, c, 400 if larga else 330)
    if len(fotos) == 2:
        arr, cs = lado_a_lado(fotos[0], fotos[1], h, 300 + o)
        c = None
        if e == "B":
            for c_ in cs:
                if c_[1] + c_[2] * 0.6 > corte[0] + (0 if h == H else 330) - corte[1] * c_[0]:
                    raise Fora("uma das caras ficava por baixo do corte")
    else:
        arr, _, c = foto(fotos[0], W, h, 560 if e == "A" else 470, 290 + o, 205)
    t = telaA(sport, arr, tag, *corte, h) if e == "A" else telaB(sport, arr, tag, corte[0], corte[1], h, c)
    t.cara = c
    return t


def _nz(d, t, z, larg, tr=-0.055, mn=40):
    while z > mn and _w(d, t, "black", z, tr) > larg:
        z -= 2
    return z


def _equil(d, t, wt, z, larg):
    """Quebra em linhas sem deixar uma palavra sozinha no fim (duas linhas: partidas a meio)."""
    ls = _quebra(d, t, wt, z, larg)
    if len(ls) == 2:
        ws = t.split()
        i = min(range(1, len(ws)), key=lambda i: max(_w(d, " ".join(ws[:i]), wt, z), _w(d, " ".join(ws[i:]), wt, z)))
        ls = [" ".join(ws[:i]), " ".join(ws[i:])]
    elif len(ls) == 3:
        ws = t.split()
        cs = [(a, b) for a in range(1, len(ws) - 1) for b in range(a + 1, len(ws))]
        a, b = min(cs, key=lambda c: max(_w(d, " ".join(p), wt, z) for p in (ws[:c[0]], ws[c[0]:c[1]], ws[c[1]:])))
        ls = [" ".join(ws[:a]), " ".join(ws[a:b]), " ".join(ws[b:])]
    return ls


def _corta(ls, n):
    return ls if len(ls) <= n else ls[:n - 1] + [ls[n - 1].rstrip(".,") + "…"]


# ---------------------------------------------------------------- resultado
def _digitos(t, x, y, v, z, c):
    t.t(x, y, str(v), "black", z if v < 10 else int(z * 0.62), c, "c")


def resultado(e, sport, fotos, tag, win, los, sets, credit, nota="", rw="", rl="", h=H):
    """win/los = lista de linhas (apelido, ou os dois do par); sets = [(vencedor, vencido)]; nota = frase curta a lima."""
    n = max(1, min(5, len(sets)))
    sets = sets[:5]
    nota = (nota or "").strip().rstrip(".")
    if e == "A":
        z, passo, st = {4: (190, 160, 158), 5: (164, 150, 136)}.get(n, (236, 186, {3: 196}.get(n, 214)))
        t = fundo(e, sport, fotos, tag, h, (640, 1000))
        b0 = 1252 - passo
        larg = W - MX - 60 - n * st
        for j, (nm, sub) in enumerate(((win, nota or rw), (los, rl))):
            y = b0 + j * passo
            for i, s in enumerate(sets):
                v, o_ = (s[0], s[1]) if j == 0 else (s[1], s[0])
                _digitos(t, W - 40 - (n - 1 - i) * st - st * 0.31, y, v, z, (ACC if j == 0 else CREAM) if v > o_ else t.off)
            zn = 50 if len(nm) == 1 else 44
            sl = _corta(_quebra(t.d, sub, "bold" if j == 0 else "med", 29, larg), 2) if sub else []
            ls = [(p, "black" if j == 0 else "bold", zn, CREAM if j == 0 else t.soft) for p in nm] + [(p, "bold" if j == 0 else "med", 29, ACC if j == 0 else t.soft) for p in sl]
            alt = sum((zn if q < len(nm) else 34) for q in range(len(ls)))
            yy = y - z * 0.36 - alt / 2
            for q, (p, wt, s_, c) in enumerate(ls):
                yy += zn if q < len(nm) else 34
                t.t(MX, yy - 6, p, wt, s_, c, maxw=larg, mn=22)
        return t.fim(credit)
    if e == "B":
        z, passo, st = {3: (258, 206, 202), 4: (206, 168, 164), 5: (176, 148, 140)}.get(n, (300, 238, 220))
        t = fundo(e, sport, fotos, tag, h, (1090, 0.5))
        larg = W - MX - 66 - n * st
        for j in (0, 1):
            for i, s in enumerate(sets):
                v, o_ = (s[0], s[1]) if j == 0 else (s[1], s[0])
                _digitos(t, W - 46 - (n - 1 - i) * st - z * 0.31, 1262 - passo + j * passo, v, z, (ACC if j == 0 else CREAM) if v > o_ else t.off)
        ls = _corta(_quebra(t.d, "beat " + " / ".join(los) + (f", {rl}" if rl and len(los) == 1 else ""), "bold", 33, larg), 2)
        if len(ls) > 1 and len(los) == 1:                              # antes de partir a linha, sai o ranking de quem perdeu
            ls = ["beat " + los[0]]
        y = 1262 - (len(ls) - 1) * 40
        for i, p in enumerate(ls):
            t.t(MX, y + i * 40, p, "bold", 33, t.soft, maxw=larg)
        zn = min(72, *[_nz(t.d, p, 72, larg, TR, 24) for p in win])
        y -= 50
        for p in reversed(win):
            t.t(MX - 2, y, p, "black", zn, tr=TR)
            y -= zn * 0.95
        nl = _quebra(t.d, nota or rw, "bold", 30, larg) if (nota or rw) else []
        if nl and len(nl) <= 2 and y - 4 - (len(nl) - 1) * 36 - 24 > 1090 - 0.5 * MX + 12:      # só se couber por baixo da linha
            for p in reversed(nl):
                t.t(MX, y - 4, p, "bold", 30, ACC, maxw=larg)
                y -= 36
        return t.fim(credit)
    t = fundo(e, sport, fotos, tag, h)
    z, passo = {3: (272, 246), 4: (232, 206), 5: (204, 180)}.get(n, (350, 310))
    cw = z * 0.68
    y0 = 1240 - (n - 1) * passo
    for i, s in enumerate(sets):
        for j in (0, 1):
            v, o_ = (s[0], s[1]) if j == 0 else (s[1], s[0])
            _digitos(t, 50 + cw * (0.5 + j) + 6 * j, y0 + i * passo, v, z, (ACC if j == 0 else CREAM) if v > o_ else t.off)
    y = y0 - z * 0.73 - 42
    ls = _corta(_quebra(t.d, "beat " + " / ".join(los) + (f", {rl}" if rl and len(los) == 1 else ""), "bold", 34, 470), 2)
    for i, p in enumerate(reversed(ls)):
        t.t(MX, y - i * 40, p, "bold", 34, t.soft)
    y -= (len(ls) - 1) * 40 + 50
    for p in reversed(win):
        t.t(MX - 2, y, p, "black", 68, tr=TR, maxw=480, mn=36)
        y -= 68
    nl = _corta(_quebra(t.d, nota or rw, "bold", 32, 440), 2) if (nota or rw) else []
    for p in reversed(nl):
        t.t(MX, y - 4, p, "bold", 32, ACC)
        y -= 38
    return t.fim(credit)


def campeao(e, sport, fotos, tag, palavra, win, los, sets, credit, nota="", rl="", h=H):
    """A palavra manda ("Champion", "Champions", "First title"); por baixo, quem ganhou, a quem e o resultado."""
    sets, nota = sets[:5], (nota or "").strip().rstrip(".")
    n = max(1, len(sets))
    if e in "AB":
        z, passo, st = {4: (128, 116, 112), 5: (112, 112, 98)}.get(n, (150, 124, 136))
        t = fundo(e, sport, fotos, tag, h, (540, 930) if e == "A" else (965, 0.42))
        base = 1262 - passo - z * 0.73 - 58
        if e == "A":
            t.t(MX - 8, base, palavra, "black", _nz(t.d, palavra, 260, W - 2 * MX + 12), ACC, tr=-0.055)
        else:
            t.t(W - 46, base, palavra, "black", _nz(t.d, palavra, 260, 770), ACC, "r", -0.055)
        larg = W - MX - 60 - n * st
        for j, nm in enumerate((win, los)):
            y = 1262 - passo + j * passo
            for i, s in enumerate(sets):
                v, o_ = (s[0], s[1]) if j == 0 else (s[1], s[0])
                _digitos(t, W - 46 - (n - 1 - i) * st - z * 0.31, y, v, z, CREAM if v > o_ else t.off)
            if j == 0:
                txt = " / ".join(nm)
                zn = _nz(t.d, txt, 76, larg, TR, 30)
                if zn < 44 and len(nm) == 2:                           # par com nomes longos: duas linhas
                    zn = min(50, *[_nz(t.d, p, 50, larg, TR, 26) for p in nm])
                    t.t(MX - 2, y - zn * 0.98, nm[0], "black", zn, tr=TR)
                    txt = nm[1]
                t.t(MX - 2, y, txt, "black", zn, tr=TR, maxw=larg, mn=26)
            else:
                t.t(MX, y - (42 if nota else 0), "beat " + " / ".join(nm) + (f", {rl}" if rl and len(nm) == 1 else ""), "bold", 34, t.soft, maxw=larg, mn=20)
                if nota:
                    t.t(MX, y, nota, "bold", 30, ACC, maxw=larg, mn=20)
        return t.fim(credit)
    t = fundo(e, sport, fotos, tag, h)
    z, passo = {3: (222, 200), 4: (186, 168), 5: (158, 143)}.get(n, (280, 250))
    cw, y0 = z * 0.68, 1240 - (n - 1) * passo
    for i, s in enumerate(sets):
        for j in (0, 1):
            v, o_ = (s[0], s[1]) if j == 0 else (s[1], s[0])
            _digitos(t, 50 + cw * (0.5 + j) + 6 * j, y0 + i * passo, v, z, CREAM if v > o_ else t.off)
    y = y0 - z * 0.73 - 40
    if nota:
        t.t(MX, y, nota, "bold", 32, ACC, maxw=470, mn=22)
        y -= 44
    t.t(MX, y, "beat " + " / ".join(los) + (f", {rl}" if rl and len(los) == 1 else ""), "bold", 34, t.soft, maxw=470, mn=22)
    y -= 54
    zn = min(80, *[_nz(t.d, p, 80, 480, TR, 30) for p in win])
    for p in reversed(win):
        t.t(MX - 2, y, p, "black", zn, tr=TR)
        y -= zn * 0.96
    t.t(MX - 6, y - 14, palavra, "black", _nz(t.d, palavra, 190, 545), ACC, tr=-0.055)
    return t.fim(credit)


# ---------------------------------------------------------------- um número (rising, notícia, spotlight, capa da semana)
def numero(e, sport, fotos, tag, num, l1, l2, cap, credit, h=H, de=None, extra=""):
    """num gigante; l1 + l2 = nome (ou título em l2); cap = o que o número quer dizer. de: valor anterior (layout C mostra 626 -> 513)."""
    if e == "A":
        t = fundo(e, sport, fotos, tag, h, (600, 980))
        z = _nz(t.d, num, 430, 610)
        t.t(W - 48, 1246, num, "black", z, ACC, "r", -0.055)
        larg = W - MX - 48 - _w(t.d, num, "black", z, -0.055) - 40
        ls = _corta(_quebra(t.d, cap, "bold", 33, larg), 4)
        y = 1246 - (len(ls) - 1) * 42
        for i, p in enumerate(ls):
            t.t(MX, y + i * 42, p, "bold", 33, maxw=larg)
        zz = _nz(t.d, l2, 78, larg, TR)
        y -= 64
        t.t(MX - 2, y, l2, "black", zz, tr=TR)
        if l1:
            t.t(MX, y - zz * 0.92, l1, "bold", 40, t.soft, maxw=larg)
        return t.fim(credit)
    if e == "B":
        d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
        ls = _corta(_quebra(d0, cap, "bold", 36, W - 2 * MX), 3)
        up = (len(ls) - 1) * 44
        t = fundo(e, sport, fotos, tag, h, (1060 - up, 0.5))
        t.t(W - 44, 1100 - up, num, "black", _nz(t.d, num, 480, 780), ACC, "r", -0.055)
        t.t(MX - 2, 1210 - up, " ".join(x for x in (l1, l2) if x), "black", 84, tr=TR, maxw=W - 2 * MX, mn=44)
        for i, p in enumerate(ls):
            t.t(MX, 1262 - up + i * 44, p, "bold", 36, t.soft)
        return t.fim(credit)
    t = fundo(e, sport, fotos, tag, h)
    if de:
        cap = extra or cap
    ls = _corta(_quebra(t.d, cap, "bold", 36, 440), 4)
    y = 1240 - (len(ls) - 1) * 45
    for i, p in enumerate(ls):
        t.t(MX, y + i * 45, p, "bold", 36)
    z = _nz(t.d, num, 430 if not de else 300, 500)
    y -= 74
    t.t(MX - 10, y, num, "black", z, ACC, tr=-0.055)
    y -= z * 0.73
    if de:
        zd = _nz(t.d, de, int(z * 0.9), 460)
        y -= 26
        t.t(MX - 10, y, de, "black", zd, t.off, tr=-0.055)
        y -= zd * 0.73
    y -= 44
    zz = _nz(t.d, l2, 84, 470, TR)
    t.t(MX - 2, y, l2, "black", zz, tr=TR)
    if l1:
        t.t(MX, y - zz * 0.92, l1, "bold", 42, t.soft, maxw=460)
    return t.fim(credit)


# ---------------------------------------------------------------- antevisão
def antevisao(e, sport, f1, f2, tag, n1, s1, n2, s2, hora, sub, credit, h=H):
    """n1/n2 = linhas do nome; hora = "14:30" (ou o dia, se não houver hora)."""
    j = lambda n: " / ".join(n)
    if e in "AB":
        t = fundo(e, sport, (f1, f2), tag, h, (560, 900) if e == "A" else (985, 0.30))
        yn, ys = (940, 984) if e == "A" else (1204, 1252)
        zn = min(_nz(t.d, j(n), 72, 478, TR) for n in (n1, n2))
        t.t(MX - 2, yn, j(n1), "black", zn, tr=TR)
        t.t(W - MX + 2, yn, j(n2), "black", zn, a="r", tr=TR)
        t.t(MX, ys, s1, "bold", 32, t.soft, maxw=380)
        t.t(W - MX, ys, s2, "bold", 32, t.soft, "r", maxw=380)
        if e == "A":
            z = _nz(t.d, hora, 290, 960)
            t.t(W / 2, 1214, hora, "black", z, ACC, "c", -0.055)
            t.t(W / 2, 1266, sub, "bold", 32, CREAM, "c", maxw=W - 2 * MX)
        else:
            t.t(W - 46, 1104, hora, "black", _nz(t.d, hora, 370, 860), ACC, "r", -0.055)
            t.t(W / 2, 1262, sub.split(". ")[0], "bold", 30, CREAM, "c", maxw=250, mn=20)
        return t.fim(credit)
    t = fundo(e, sport, (f1, f2), tag, h)
    for y, n, s in ((250, n1, s1), (1180 - 66 * (len(n2) - 1), n2, s2)):
        for p in n:
            t.t(MX - 2, y, p, "black", 68, tr=TR, maxw=470, mn=36)
            y += 66
        t.t(MX, y - 18, s, "bold", 33, t.soft, maxw=440)
    m = re.match(r"^(\d{1,2}):(\d\d)$", hora)
    if m:
        t.t(MX - 10, 640, m.group(1).zfill(2), "black", 325, ACC, tr=-0.055)
        t.t(MX - 10, 902, m.group(2), "black", 325, ACC, tr=-0.055)
        t.t(MX, 962, sub.split(". ")[0], "bold", 34, maxw=440)
    else:
        z = _nz(t.d, hora, 300, 500)
        t.t(MX - 6, 780, hora, "black", z, ACC, tr=-0.055)
        t.t(MX, 850, sub.split(". ")[0], "bold", 34, maxw=440)
    return t.fim(credit)


# ---------------------------------------------------------------- listas
def _cabe(d, nm, larg, n):
    """Antes de encolher muito: "Aleksandr Shevchenko" -> "A. Shevchenko"."""
    if _w(d, nm, "bold", n) > larg and len(nm.split()) > 1 and "/" not in nm and "&" not in nm:
        nm = f"{nm[0]}. {_apelido(nm)}"
        if _w(d, nm, "bold", int(n * 0.85)) > larg and len(nm.split()) > 2:
            nm = " ".join(nm.split()[:2])
    return nm


def _sem_pts(cols, labels):
    """Duas colunas: "4,522 pts" ocupa o espaço dos nomes; a unidade passa para a etiqueta da coluna."""
    rs = [r for c in cols for r in c]
    if len(cols) == 2 and all(r["r"].endswith(" pts") or not r["r"] for r in rs) and any(r["r"] for r in rs):
        cols = [[dict(r, r=r["r"].replace(" pts", "")) for r in c] for c in cols]
        labels = [f"{_bonito(l).split(' · ')[0]}, points" if l else l for l in labels]
    return cols, labels


def _linhas(t, rs, x0, x1, y, passo, n, col):
    """rs = [{l, n, r, sub, hot}]; y = base da 1.ª linha."""
    for i, r in enumerate(rs):
        yy = y + i * passo
        t.linha(x0, x1, yy - passo * 0.68 if not r.get("sub") else yy - n * 1.15)
        c = ACC if r.get("hot") else CREAM
        rw = t.t(x1, yy, r["r"], "black", n - 1, c, "r", maxw=(x1 - x0) * 0.42, mn=17)[0] if r.get("r") else 0
        t.t(x0, yy, r["l"], "black", n, c, maxw=col - 10, mn=18)
        larg = x1 - x0 - col - rw - (16 if rw else 0)
        if "/" in str(r["n"]) and _w(t.d, str(r["n"]), "bold", n * 0.8) > larg:      # par: "F. Navarro / M. Di Nenno" -> "Navarro / Di Nenno"
            r = dict(r, n=re.sub(r"(^|/ )[A-ZÀ-Ý]\. ", r"\1", str(r["n"])))
        t.t(x0 + col, yy, _cabe(t.d, str(r["n"]), larg, n), "bold", n, c, maxw=larg, mn=19)
        if r.get("sub"):
            t.t(x0 + col, yy + n * 0.86, r["sub"], "med", max(19, int(n * 0.66)), t.soft, maxw=x1 - x0 - col, mn=15)


def _col(d, cols, n):
    return max([_w(d, str(r["l"]), "black", n) for c in cols for r in c] + [28]) + n * 0.55


def lista(e, sport, photo, tag, num, tit, sub, cols, labels, credit, foot="", h=H):
    """cols = 1 ou 2 listas de {l, n, r, sub, hot}; num = o número gigante da história."""
    cols, labels = _sem_pts([c for c in cols if c][:2], list(labels or []))
    sub = _bonito(sub).replace(" · ", ", ") if sub else ""
    dois = any(r.get("sub") for c in cols for r in c)
    nmax = max(len(c) for c in cols)
    lab = [_bonito(l).replace(" · ", ", ") for l in labels] if len(cols) == 2 and any(labels) else []
    if e in "AB":
        passo = {1: 104, 2: 104, 3: 96, 4: 80, 5: 66, 6: 56, 7: 50}.get(nmax, 45) if not dois else {1: 120, 2: 120, 3: 112, 4: 92, 5: 78, 6: 68}.get(nmax, 60)
        n = 36 if passo >= 56 else 31
        ultimo = 1256 - (30 if foot else 0) - (n * 0.86 if dois else 0)
        topo = ultimo - (nmax - 1) * passo
        ytab = topo - passo * 0.68 - (52 if lab else 6)                 # base do bloco do título
        ls_s = 40 if sub else 0
        if e == "A":
            base = ytab - 22
            t = fundo(e, sport, [photo], tag, h, (max(250, base - 450), base - 70))
            z = _nz(t.d, num, 330, 540)
            t.t(W - 48, base, num, "black", z, ACC, "r", -0.055)
            larg = W - MX - 48 - _w(t.d, num, "black", z, -0.055) - 34
            zt = 64
            tl_ = _equil(t.d, tit, "black", zt, larg)
            while zt > 38 and (len(tl_) > 3 or max(_w(t.d, p, "black", zt, TR) for p in tl_) > larg):
                zt -= 2
                tl_ = _equil(t.d, tit, "black", zt, larg)
            sl = _corta(_quebra(t.d, sub, "bold", 30, larg), 2) if sub else []
            y = base - (len(sl) - 1) * 37 if sl else base
            for i, p in enumerate(sl):
                t.t(MX, y + i * 37, p, "bold", 30, CREAM, maxw=larg)
            y = y - 52 if sl else base
            for p in reversed(tl_):
                t.t(MX - 2, y, p, "black", zt, tr=TR)
                y -= zt
        else:
            y = ytab - 24
            base = y - ls_s - 106
            t = fundo(e, sport, [photo], tag, h, (base + 40, 0.36))
            z = _nz(t.d, num, 380, 620)
            while t.cara and z > 200 and W - 46 - _w(t.d, num, "black", z, -0.055) < t.cara[0] + t.cara[2] * 0.5 and base + t.o - z * 0.73 < t.cara[1] + t.cara[2] * 0.75:
                z -= 6                                                 # o número nunca toca na cara
            t.t(W - 46, base, num, "black", z, ACC, "r", -0.055)
            if sub:
                t.t(MX, y, sub, "bold", 31, t.soft, maxw=W - 2 * MX, mn=20)
            t.t(MX - 2, y - (44 if sub else 0), tit, "black", 72, tr=TR, maxw=W - 2 * MX, mn=40)
        xs = [(MX, W - MX)] if len(cols) == 1 else [(MX, W // 2 - 20), (W // 2 + 20, W - MX)]
        for (x0, _), l in zip(xs, lab):
            t.t(x0, topo - passo * 0.68 - 16, l, "bold", 26, t.soft, maxw=460)
        for (x0, x1), c in zip(xs, cols):
            _linhas(t, c, x0, x1, topo, passo, n, _col(t.d, [c], n))
        if foot:
            t.t(MX, 1284, foot, "med", 21, t.soft, maxw=W - 2 * MX)
        return t.fim(credit)
    t = fundo(e, sport, [photo], tag, h, larga=True)
    total = sum(len(c) for c in cols)
    cheio = total + (total * 0.45 if dois else 0) > 8
    z = _nz(t.d, num, 250 if cheio else 330, 540)
    y = 160 + z * 0.73 + (0 if cheio else 20)
    t.t(MX - 10, y, num, "black", z, ACC, tr=-0.055)
    zt = 54 if cheio else 64
    tl_ = _equil(t.d, tit, "black", zt, 500)
    while zt > 36 and (len(tl_) > 3 or max(_w(t.d, p, "black", zt, TR) for p in tl_) > 500):
        zt -= 2
        tl_ = _equil(t.d, tit, "black", zt, 500)
    y += zt * 0.73 + 34
    for p in tl_:
        t.t(MX - 2, y, p, "black", zt, tr=TR)
        y += zt
    y -= zt
    if sub:
        for p in _corta(_quebra(t.d, sub, "bold", 28, 480), 2):
            y += 38
            t.t(MX, y, p, "bold", 28, t.soft)
    y += 30
    fim = 1268 - (34 if foot else 0)
    cab = (44 if lab else 0)
    unid = sum(len(c) for c in cols)
    passo = min(66 if not dois else 104, (fim - y - len(cols) * cab - (len(cols) - 1) * 14) / unid)
    n = int(min(34, passo * (0.66 if not dois else 0.42)))
    if n < 19:
        raise Fora("a lista não cabe na coluna")
    folga = max(0, (fim - y - len(cols) * cab - (len(cols) - 1) * 14 - passo * unid))
    y += min(folga * 0.5, 60)
    col = _col(t.d, cols, n)
    for i, c in enumerate(cols):
        if lab:
            y += 34
            t.t(MX, y, lab[i] if i < len(lab) else "", "bold", 27, t.soft, maxw=500)
            y += 10
        _linhas(t, c, MX, 566, y + passo * 0.68 if not dois else y + n * 1.15, passo, n, col)
        y += passo * len(c) + 14
    if foot:
        for i, p in enumerate(_corta(_quebra(t.d, foot, "med", 19, 560), 2)):
            t.t(MX, 1262 + i * 24 - 2, p, "med", 19, t.soft)
    return t.fim(credit)


# ---------------------------------------------------------------- vários resultados (stories do dia, campeões)
def resultados(e, sport, fotos, tag, tit, rows, credit, h=H, sub=""):
    """rows = [(nome, frase, [(a, b)])], até 5."""
    rows = rows[:5]
    n = len(rows)
    def sets(t, x1, y, z, st, ss):
        for i, (a, b) in enumerate(ss):
            t.t(x1 - (len(ss) - 1 - i) * st, y, f"{a}-{b}", "black", z if max(a, b) < 10 else int(z * 0.8), ACC if a > b else tuple(int(p * 0.75 + q * 0.25) for p, q in zip(t.off, t.soft)), "r", -0.02)
    if e in "AB":
        passo = {1: 130, 2: 130, 3: 126, 4: 110, 5: 94}[n]
        topo = 1240 - (n - 1) * passo
        base = topo - (120 if n < 5 else 100)
        t = fundo(e, sport, fotos, tag, h, (base - 440, base - 40) if e == "A" else (topo - 76 + 0.4 * MX, 0.40))
        if e == "A":
            t.t(MX - 4, base, tit, "black", 150, CREAM, tr=-0.045, maxw=W - 2 * MX, mn=60)
        else:
            t.t(W - 46, base - 6, tit, "black", 158, ACC, "r", -0.045, maxw=760, mn=60)
        if sub and e == "A":
            t.t(W - MX, base - 6, sub, "bold", 30, ACC, "r", maxw=380)
        for i, (nm, fr, ss) in enumerate(rows):
            y = topo + i * passo
            st = 138 if len(ss) <= 3 else 108
            larg = W - 2 * MX - len(ss) * st - 6
            if i:
                t.linha(MX, W - MX, y - passo * 0.68)
            t.t(MX, y - 12, nm, "black", 48, CREAM, tr=-0.02, maxw=larg, mn=26)
            t.t(MX, y + 25, fr, "med", 28, t.soft, maxw=larg, mn=18)
            sets(t, W - MX, y + 8, 58 if len(ss) <= 3 else 44, st, ss)
        return t.fim(credit)
    t = fundo(e, sport, fotos, tag, h)
    passo = {1: 270, 2: 270, 3: 250, 4: 214, 5: 178}[n]
    y = 1240 - (n - 1) * passo
    t.t(MX - 6, y - (240 if n < 5 else 190), tit, "black", 126, ACC, tr=-0.045, maxw=520, mn=60)
    for i, (nm, fr, ss) in enumerate(rows):
        yy = y + i * passo
        k = 1 if n < 5 else 0.84
        st = 148 if len(ss) <= 3 else 106
        t.t(MX - 1, yy - 128 * k, nm, "black", int(58 * k), CREAM, tr=TR, maxw=500, mn=28)
        t.t(MX, yy - 86 * k, fr, "med", int(30 * k), t.soft, maxw=490, mn=18)
        for j, (a, b) in enumerate(ss):
            t.t(MX - 2 + j * st, yy, f"{a}-{b}", "black", int((70 if len(ss) <= 3 else 50) * k) if max(a, b) < 10 else int(54 * k), ACC if a > b else tuple(int(p * 0.75 + q * 0.25) for p, q in zip(t.off, t.soft)), tr=-0.03)
    return t.fim(credit)


# ---------------------------------------------------------------- três jogadores (capa do Rising)
def trio(e, sport, itens, tag, tit, sub, credit, h=H):
    """itens = [(foto, "+113", apelido)] (2 ou 3)."""
    itens, n, o = itens[:3], len(itens[:3]), 0 if h == H else 190
    deep = np.array(DEEP[sport], np.float32)
    if e == "C":
        w, passo = 600, (h - (256 if h == H else 690)) // n
        a = np.zeros((h, W, 3), np.float32) + deep
        y0 = 130 if h == H else 330
        for i, (fp, _, _) in enumerate(itens):
            ph, pad, _ = foto(fp, w, passo - 14, 340, (passo - 14) * 0.45, 165, True)
            m = (np.clip((_yx(passo - 14, w)[1] - pad) / 200, 0, 1) ** 1.3)[..., None]
            yy = y0 + i * passo
            a[yy:yy + passo - 14, W - w:] = deep * (1 - m) + ph * m
        t = Tela(sport, a, tag, h)
        for i, (_, num, nm) in enumerate(itens):
            yy = y0 + i * passo + (passo - 14) * 0.62 - t.o
            t.t(MX - 8, yy, num, "black", _nz(t.d, num, 210, 470), ACC, tr=-0.055)
            t.t(MX, yy + 62, nm, "black", 54, tr=TR, maxw=440, mn=30)
        t.t(MX, 1262, tit + (", " + sub[:1].lower() + sub[1:] if sub else ""), "bold", 30, t.soft, maxw=W - 2 * MX)
        return t.fim(credit)
    lean = 40 if e == "A" else 110
    larg = W // n + 2 * lean
    y, x = _yx(h)
    a = None
    for i, (fp, _, _) in enumerate(itens):
        x0 = int(np.clip(W * i / n - lean, 0, W - larg))
        ph, _, _ = foto(fp, larg, h, int(W * (i + 0.5) / n - x0), 420 + o, 175)
        cam = np.zeros((h, W, 3), np.float32)
        cam[:, x0:x0 + larg] = ph
        if a is None:
            a = cam
            continue
        e_ = W * i / n + lean - (y / h) * lean * 2
        m, g = np.clip(x - e_, 0, 1)[..., None], np.clip(4 - np.abs(x - e_), 0, 1)[..., None]
        a = (a * (1 - m) + cam * m) * (1 - g) + np.array(ACC, np.float32) * g
    t = telaA(sport, a, tag, 560, 930, h) if e == "A" else telaB(sport, a, tag, 965, 0.24, h)
    for i, (_, num, nm) in enumerate(itens):
        cx = W * (i + 0.5) / n
        yy = 1010 if e == "A" else 965 - 0.24 * cx + 150
        t.t(cx, yy, num, "black", _nz(t.d, num, 170, W / n - 30), ACC, "c", -0.05)
        t.t(cx, yy + 48, nm, "bold", 38, CREAM, "c", maxw=W / n - 40, mn=22)
    t.t(MX - 2, 1206 if e == "A" else 1216, tit, "black", 92 if e == "A" else 62, tr=TR, maxw=W - 2 * MX)
    t.t(MX, 1262, sub, "bold", 32, t.soft, maxw=W - 2 * MX)
    return t.fim(credit)


# ---------------------------------------------------------------- texto (notícias): a etiqueta é a palavra gigante
def noticia(e, sport, photo, badge, head, corpo, fonte, credit, h=H):
    badge = _frase(badge or "News")
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    larg = W - 2 * MX if e in "AB" else 500
    zh, mx = (56, 3) if e in "AB" else (52, 7)
    while zh > 34 and len(_quebra(d0, head, "black", zh, larg)) > mx:
        zh -= 2
    hl = _quebra(d0, head, "black", zh, larg)
    lim = 4 if e in "AB" else 8
    fr, sm = re.split(r"(?<=[.!?])\s+", (corpo or "").strip()), []
    for k in range(len(fr), 0, -1):                                    # corta no fim de uma frase, nunca a meio
        sm = _quebra(d0, " ".join(fr[:k]), "med", 29, larg)
        if len(sm) <= lim:
            break
    sm = sm if len(sm) <= lim else []
    alt = (len(hl) - 1) * zh * 1.04 + (24 + len(sm) * 38 if sm else 0) + (50 if fonte else 0)
    y = 1262 - alt
    if e == "A":
        t = fundo(e, sport, [photo], "News", h, (y - 560, y - 120))
        t.t(MX - 5, y - zh - 22, badge, "black", 170, ACC, tr=-0.05, maxw=W - 2 * MX, mn=70)
    elif e == "B":
        t = fundo(e, sport, [photo], "News", h, (y - zh - 26, 0.34))
        t.t(W - 46, y - zh - 26, badge, "black", 170, ACC, "r", -0.05, maxw=700, mn=70)
    else:
        t = fundo(e, sport, [photo], "News", h)
        bl = _quebra(t.d, badge, "black", 118, 480)
        zb = min(118, *[_nz(t.d, p, 118, 490, -0.05) for p in bl])
        for i, p in enumerate(reversed(bl)):
            t.t(MX - 5, y - zh - 26 - i * zb * 0.92, p, "black", zb, ACC, tr=-0.05)
    for i, p in enumerate(hl):
        t.t(MX - 1, y + i * zh * 1.04, p, "black", zh, tr=-0.02)
    y += (len(hl) - 1) * zh * 1.04 + 24
    for p in sm:
        y += 38
        t.t(MX, y, p, "med", 29, t.soft)
    if fonte:
        t.t(MX, 1262, "Source: " + fonte, "bold", 27, CREAM, maxw=larg)
    return t.fim(credit)


# ---------------------------------------------------------------- ligações: ténis e padel, resultados
def _linhas_nome(ps):
    return [_apelido(ps[0]["name"])] if len(ps) == 1 else [p.get("short") or p["name"].split()[-1] for p in ps]


def _etiqueta(d_):
    r = _bonito(d_.get("round"))
    t = _onde(d_.get("level"), (d_.get("tournament") or "").split(" · ")[0])
    r = {"finals": "final", "group stage": ""}.get(r.lower(), r.lower() if not re.search(r"\d", r) else {"1/16-finals": "round of 32", "1/8-finals": "round of 16", "1/32-finals": "round of 64"}.get(r.lower(), r.replace("Round", "round")))
    return ", ".join(x for x in (t, r) if x)


def _res(e, d_, nota):
    s = d_.get("sport", "tennis")
    return resultado(e, s, [d_["photo"]], _etiqueta(d_), _linhas_nome(d_["winners"]), _linhas_nome(d_["losers"]), [tuple(x) for x in d_["sets"]], d_.get("credit"),
                     nota, _rk(d_["winners"]), _rk(d_["losers"]))


def result_c(e, d_):
    if not d_.get("photo"):
        return None
    return _res(e, d_, d_.get("line"))


def result_a(e, d_):
    if not d_.get("photo"):
        return None
    if "UPSET" in (d_.get("kicker") or "").upper():
        r = _rk(d_["winners"])
        return _res(e, d_, "Upset" + (f", {r}" if r and len(d_["winners"]) == 1 else ""))
    return _res(e, d_, d_.get("line"))


def result_b(e, d_):
    if not d_.get("photo"):
        return None
    k = (d_.get("kicker") or "").upper()
    if "CHAMPION" in k or "TITLE" in k:
        t = "First title" if "FIRST" in k else "Champion" if len(d_["winners"]) == 1 else "Champions"
        ln = (d_.get("line") or "").strip().rstrip(".")
        return campeao(e, d_.get("sport", "tennis"), [d_["photo"]], _etiqueta(dict(d_, round="")), t, _linhas_nome(d_["winners"]), _linhas_nome(d_["losers"]), [tuple(x) for x in d_["sets"]],
                       d_.get("credit"), ln if len(ln) <= 26 else "", _rk(d_["losers"]))
    return _res(e, d_, d_.get("line"))


def match(e, d):
    if not (d.get("winner") or {}).get("photo"):
        return None
    import photo_cards
    m = photo_cards._modern_dict(d)
    return (result_b if "TITLE" in m["kicker"] or "CHAMPION" in m["kicker"] else result_a if "UPSET" in m["kicker"] else result_c)(e, m)


def champion(e, d_):
    if not d_.get("photo"):
        return None
    f = d_["final"]
    return result_b(e, {"sport": d_.get("sport", "tennis"), "kicker": "CHAMPION", "level": d_.get("level"), "tournament": d_.get("tournament"), "round": "final",
                        "winners": [{"name": d_["name"], "rank": d_.get("rank")}], "losers": [{"name": f.get("opp") or "", "rank": f.get("opp_rank")}],
                        "sets": f["sets"], "photo": d_["photo"], "credit": d_.get("credit"), "line": ""})


def _hora(when):
    """'TODAY · 14:30 UTC' -> ('14:30', 'Today, UTC'); sem hora, o dia passa a ser o número."""
    w = _bonito((when or "").replace(" · ", ", "))
    m = re.search(r"\b(\d{1,2}:\d\d)\b", w)
    if m:
        return m.group(1), ", ".join(x.strip(" ,") for x in (w[:m.start()], w[m.end():]) if x.strip(" ,"))
    return w or "Final", ""


def preview(e, d):
    a, b = d["p1"], d["p2"]
    if not (a.get("photo") and b.get("photo")):
        return None
    r = lambda p: f"No. {p['rank']}" if isinstance(p.get("rank"), int) and p["rank"] > 0 else ""
    hh = d.get("h2h")
    hora, dia = _hora(d.get("when"))
    sub = ". ".join(x for x in (dia, f"Head to head {hh['p1_wins']}-{hh['p2_wins']}" if hh else "Who takes it?") if x)
    tag = _onde(d.get("level"), d.get("tournament")) + ", " + _bonito(d.get("round") or "final").lower()
    return antevisao(e, "tennis", a["photo"], b["photo"], tag, [_apelido(a["name"])], r(a), [_apelido(b["name"])], r(b), hora, sub, _credito([a.get("credit"), b.get("credit")]))


def padel_preview(e, d):
    phs = d.get("photos") or []
    if len(phs) < 2 or not all(p and p.get("path") for p in phs[:2]):
        return None
    from padel.cards import _sur
    rk, teams = d.get("ranks") or {}, d.get("teams") or [None, None]
    def sub(i, pr):
        r = [f"No. {rk[str(p.get('id'))]}" for p in pr if rk.get(str(p.get("id")))]
        return teams[i] or " and ".join(dict.fromkeys(r))
    a, b = d["pairs"][:2]
    hora, dia = _hora(d.get("when"))
    return antevisao(e, "padel", phs[0]["path"], phs[1]["path"], ", ".join(x for x in (_onde(d.get("level"), d.get("tournament")), "final") if x), [_sur(p) for p in a], sub(0, a),
                     [_sur(p) for p in b], sub(1, b), hora, ". ".join(x for x in (dia, "Who takes it?") if x), _credito([p.get("credit") for p in phs[:2]]))


_num = lambda v: int(str(v).split("(")[0] or 0)


def padel_champions(e, d):
    from padel.cards import _sur
    fins = d["finals"][:2]
    ph = [f["photo"] for f in fins if (f.get("photo") or {}).get("path")]
    if not ph:
        return None
    par = lambda ps: [_sur(p) for p in ps]
    sets = lambda f: [(_num(a), _num(b)) for a, b in f["sets"]]
    tag, cr = ", ".join(x for x in (_onde(d.get("level"), d.get("tournament")), "finals" if len(fins) == 2 else "final") if x), _credito([p.get("credit") for p in ph])
    if len(fins) == 1:
        return campeao(e, "padel", [ph[0]["path"]], tag, "Champions", par(fins[0]["winners"]), par(fins[0]["losers"]), sets(fins[0]), cr)
    return resultados(e, "padel", [p["path"] for p in ph], tag, "Champions", [(" / ".join(par(f["winners"])), "beat " + " / ".join(par(f["losers"])), sets(f)) for f in fins], cr)


def nacoes(e, d):
    ph = d.get("photo") or {}
    if not ph.get("path"):
        return None
    ties = d["ties"][:2]
    ns = {t["winner"] for t in ties}
    rows = []
    for t in ties:
        rows.append((f"{t['label']}: {t['winner']}", f"beat {t['loser']}", [tuple(int(x or 0) for x in t["score"])]))
    return resultados(e, "padel", [ph["path"]], ", ".join(x for x in (_onde(d.get("level"), d.get("tournament")), "final") if x), next(iter(ns)) if len(ns) == 1 else "Champions", rows, ph.get("credit"))


# ---------------------------------------------------------------- ligações: listas
def _linha(l, n, r="", sub="", hot=False):
    r, sub = " ".join(str(r or "").replace(" · ", ", ").split()), " ".join(str(sub or "").replace(" · ", ", ").split())
    if len(r) > 13:
        r, sub = "", ", ".join(x for x in (r, sub) if x)
    return {"l": str(l), "n": n, "r": r, "sub": sub, "hot": hot}


def lista_tenis(e, d_):
    """modern_cards.card_list: Road, Climbers, Power Ranking, Qualifier watch."""
    secs = [s for s in d_["sections"] if s.get("hero")][:2]
    k = next((i for i, s in enumerate(secs) if s["hero"].get("photo")), None)
    if k is None:
        return None
    cols, nums, tem_sub = [], [], False
    for s in secs:
        h_, rows = s["hero"], s.get("rows") or []
        big, sub = str(h_.get("big") or ""), h_.get("sub") or ""
        pos = re.sub(r"^No\.?\s*", "", big)
        subida = any(str(r[0]).startswith("▲") for r in rows) or "▲" in str(h_.get("move") or "")
        if subida and h_.get("move"):
            l, r, num = f"+{h_['move']}", f"No. {pos}", f"+{h_['move']}"
        elif re.match(r"^\d+-\d+", sub):                              # Power Ranking: vitórias-derrotas é o número da história
            l, r, num = pos, re.match(r"^\d+-\d+", sub).group(0), re.match(r"^\d+-\d+", sub).group(0)
            rows = [(a, n_, re.match(r"^\S*", str(r_)).group(0)) for a, n_, r_ in rows]
        elif "win" in big:
            l, r, num = f"{big.split()[0]}W", sub, big.split()[0]
        else:
            m = re.match(r"^(\d+)\s*pts?\b", sub)
            l, r, num = pos, f"−{m.group(1)} pts" if m else ("level" if "level" in sub else sub), pos
        rs = [_linha(l, h_["name"], r, hot=True)]
        for a, n_, r_ in rows[:3 if len(secs) == 2 else 6]:
            rs.append(_linha(str(a).replace("▲", "+"), n_, re.sub(r"^No\. \d+ → (\d+)$", r"No. \1", str(r_)) if subida else r_))
        if any(x["sub"] for x in rs):                                  # numa lista, ou todas as linhas têm 2.ª linha, ou nenhuma
            for x in rs:
                x["sub"], x["r"] = x["sub"] or x["r"], ""
        cols.append(rs)
        nums.append(num)
    if any(x["sub"] for c in cols for x in c):
        for c in cols:
            for x in c:
                x["sub"], x["r"] = x["sub"] or x["r"], ""
    kk = (d_.get("kicker") or "").upper()
    tag = ", ".join(x for x in ("" if "OFFICIAL" in kk else _frase(kk), _bonito(d_.get("date"))) if x)
    h_ = secs[k]["hero"]
    return lista(e, d_.get("sport", "tennis"), h_["photo"], tag, nums[k], d_["title"], d_.get("sub"), cols, [s.get("label") for s in secs],
                 (d_.get("credits") or [None] * 2)[min(k, len(d_.get("credits") or [0]) - 1)] if d_.get("credits") else None, d_.get("foot") or "")


def feature(e, d, theme="tennis"):
    """feature_card: Race, New pair, Climbers antigo... d["num"] = número gigante (sem ele, o da 1.ª linha)."""
    phs = [p for p in d.get("photos") or [] if p and p.get("path")]
    if not phs:
        return None
    quentes = [r for r in (d.get("rows") or []) + [r for _, rs in d.get("cols") or [] for r in rs] if not r.get("section")]
    todas = all(r.get("hot") for r in quentes)
    junta = lambda r: _linha(r.get("left") or "", r.get("name") or "", "" if str(r.get("right") or "").isupper() else r.get("right") or "", r.get("sub") or "", bool(r.get("hot")) and not todas)
    def arruma(rs):
        if all(x["sub"] and len(x["sub"]) <= 13 and not x["r"] for x in rs):
            for x in rs:
                x["r"], x["sub"] = x["sub"], ""
        return rs
    cols, labels = [], []
    if d.get("cols"):
        for lab, rs in d["cols"]:
            if rs:
                cols.append(arruma([junta(r) for r in rs][:6]))
                labels.append(lab.split(" · ")[0])
    else:
        cur = []
        for r in d.get("rows") or []:
            if r.get("section"):
                if cur:
                    cols.append(arruma(cur))
                    cur = []
                labels.append(r["section"])
            else:
                cur.append(junta(r))
        if cur:
            cols.append(arruma(cur[:8]))
    if not cols or len(cols) > 2:
        return None
    tags = [_frase(t) for t in d.get("tags") or [] if t]
    _destaca(cols, phs[0])
    return lista(e, theme, phs[0]["path"], ", ".join(tags[:2]), str(d.get("num") or cols[0][0]["l"]), d.get("title") or "", d.get("subtitle") or d.get("section") or "",
                 cols, labels, _credito([phs[0].get("credit")]), d.get("foot") or "")


def _destaca(cols, ph):
    """A lima fica a linha de quem está na foto. Devolve essa linha, ou None se a pessoa da foto não estiver na lista."""
    plano = lambda t: "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c)).lower()
    ps = [w for w in re.split(r"[\s.\-]+", plano(ph.get("label") or ph.get("name"))) if len(w) > 2]
    best = None
    for c in cols:
        for r in c:
            r["hot"] = False
            ws = set(re.split(r"[\s./\-]+", plano(r["n"])))
            k = sum(1 for w in ps if w in ws)
            if k and (best is None or k > best[0]):
                best = (k, r)
    if best:
        best[1]["hot"] = True
    return best[1] if best else None


def top10(e, d, theme="padel"):
    rows = [_linha(r["left"], r["name"], r["points"], hot=bool(r.get("hot"))) for r in d["rows"][:10]]
    novo = next((r["l"] for r in rows if r["hot"]), "10")
    cols = [rows] if e == "C" else [rows[:5], rows[5:]]
    return lista(e, theme, d["photo"], ", ".join(["Top 10"] + [_bonito(t).lower() for t in (d.get("tags") or [])[1:]]), novo, "New in the top 10", d.get("subtitle") or "", cols, [], d.get("credit"),
                 d.get("foot") or "")


def lista_padel(e, d):
    """padel.cards.list2_card (Road to the Top 50...). d["photo"] = {path, credit} de um dos jogadores."""
    ph = d.get("photo") or {}
    if not ph.get("path"):
        return None
    cols, labs = [], []
    for lab, rows in d["cols"]:
        if rows:
            cols.append([_linha(r.get("rank") or "", r["name"], str(r.get("value") or "").replace("▲", "+"), hot=i == 0) for i, r in enumerate(rows[:5])])
            labs.append(lab)
    alvo = _destaca(cols, ph) or cols[0][0]
    return lista(e, "padel", ph["path"], d.get("date") or "", str(alvo["l"]), d["title"], d.get("subtitle"), cols, labs, ph.get("credit"), d.get("note") or "")


def antevisao_torneio(e, d):
    """padel.cards.tour_preview_card: cabeças de série; o número é o dia em que começa."""
    from padel.cards import pc
    phs = [p for p in d.get("photos") or [] if p and p.get("path")]
    if not phs:
        return None
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})", d.get("when") or "")
    num = f"{int(m.group(1))} {m.group(2).capitalize()}" if m else "Next"
    cols, labs = [], []
    for lab, rows in d["cols"]:
        if rows:
            cols.append([_linha(sd, " / ".join(p.get("short") or (pc.split_name(p.get("name"))[1] or p.get("name") or "") for p in pr), hot=i == 0) for i, (sd, pr) in enumerate(rows[:4])])
            labs.append(lab)
    _destaca(cols, phs[0])
    return lista(e, "padel", phs[0]["path"], d.get("level"), num, _bonito(d.get("tournament")), f"Top seeds, {d['city']}" if d.get("city") else "Top seeds", cols, labs, phs[0].get("credit"),
                 "Defending champions: " + d["champions"].replace(" · ", ", ") if d.get("champions") else "")


def _foto_de(nome):
    """(caminho, crédito) de uma foto que serve para posts, ou (None, None)."""
    try:
        import result_card as rc
        return rc.find_post_photo({"name": nome})
    except Exception:
        return None, None


def recordes(e, data, month_label, month=None):
    rec, cats, *_ = data
    import features
    rows, foto_, num = [], None, ""
    for key, _l in cats:
        for g in ("men", "women"):
            t = (rec.get(g, {}).get(key) or [None])[0]
            if t:
                rows.append((str(t[key]), t["name"], features.SHORT[key].capitalize().replace("6-0", "6-0")))
    if len(rows) < 4:
        return None
    for i, r in enumerate(rows):
        fp, cr = _foto_de(r[1])
        if fp:
            foto_, num = (fp, cr), i
            break
    if not foto_:
        return None
    rows = [rows[num]] + [r for i, r in enumerate(rows) if i != num]
    ls = [_linha(a, b, sub=c, hot=i == 0) for i, (a, b, c) in enumerate(rows[:6 if e == "C" else 8])]
    cols = [ls] if e == "C" else [ls[0::2], ls[1::2]]
    return lista(e, "tennis", foto_[0], month_label, ls[0]["l"], f"{month_label.split()[0]} in records", "Main draws, singles", cols, [], foto_[1])


def numeros_ano(e):
    """2026 in review, 29/12: a época em números."""
    import season_review as sr
    its = sr.numbers_tiles()
    foto_ = k = None
    for i, (_, _, who) in enumerate(its):
        fp, cr = _foto_de(who.split(" · ")[0]) if " & " not in who and " " in who else (None, None)
        if fp:
            foto_, k = (fp, cr), i
            break
    if not foto_:
        return None
    its = [its[k]] + [x for i, x in enumerate(its) if i != k]
    ls = [_linha(a, c.split(" · ")[0], sub=b, hot=i == 0) for i, (a, b, c) in enumerate(its[:6])]
    cols = [ls] if e == "C" else [ls[0::2], ls[1::2]]
    return lista(e, "tennis", foto_[0], "2026 in review", ls[0]["l"], "2026 in numbers", "The season at a glance", cols, [], foto_[1])


def subida(e, d):
    """photo_cards.render_rank_news: entrada no top 100."""
    if not d.get("photo"):
        return None
    p = d["player"].split()
    ap = _apelido(d["player"])
    de = d.get("rank_before") or 0
    cap = (d.get("headline") or "").rstrip(".") or f"in the {d.get('system') or ''} ranking"
    if de:
        cap += f", from No. {de}"
    return numero(e, "tennis", [d["photo"]], f"{d.get('system') or ''} ranking", str(d["rank_now"]), d["player"][:-len(ap)].strip() if len(p) > 1 else "", ap, cap, d.get("credit"),
                  de=str(de) if de else None, extra=(d.get("headline") or "").rstrip("."))


# ---------------------------------------------------------------- ligações: notícias
def _noticia(e, data, h):
    if not (data.get("photo") and os.path.exists(data["photo"])):
        return None
    import news_card
    sp = "padel" if "PADEL" in (getattr(news_card, "WORD", "") or "").upper() else "tennis"
    return noticia(e, sp, data["photo"], data.get("badge"), data["headline"], data.get("summary") or "", data.get("source") or "", data.get("photo_credit"), h)


def news(e, data):
    return _noticia(e, data, H)


def news_story(e, data):
    return _noticia(e, data, SH)


# ---------------------------------------------------------------- stories: devolvem (imagem, tags)
def _tag(handle, e, y=700, x=None):
    import stories_design as sd
    return sd._tag(handle, x if x is not None else W * (0.72 if e == "C" else 0.5), y)


def st_champion(e, sp, c):
    if not c.get("photo"):
        return None
    t = (c.get("title") or "CHAMPION").upper()
    f = lambda n: [p.strip() for p in n.split("/")] if "/" in n else [_apelido(n)]
    rk = lambda k: f"No. {c[k]}" if c.get(k) and "/" not in c["name"] else ""
    up = "UPSET" in t
    if not up:
        im = campeao(e, sp, [c["photo"]], _etiqueta({"level": c.get("level"), "tournament": c.get("tournament")}), "Champions" if "/" in c["name"] and t == "CHAMPION" else _bonito(t).capitalize(),
                     f(c["name"]), f(c.get("opp") or ""), [tuple(x) for x in c["sets"]], c.get("credit"), "", rk("opp_rank"), SH)
        return im, _tag(c.get("handle"), e)
    nota = "Upset" + (f", {rk('rank')}" if rk("rank") else "")
    im = resultado(e, sp, [c["photo"]], _etiqueta({"level": c.get("level"), "tournament": c.get("tournament"), "round": c.get("round") or ""}), f(c["name"]), f(c.get("opp") or ""),
                   [tuple(x) for x in c["sets"]], c.get("credit"), nota, rl=rk("opp_rank"), h=SH)
    return im, _tag(c.get("handle"), e)


def st_results(e, sp, day_label, rows):
    if not rows or not rows[0].get("photo"):
        return None
    f = lambda n: n if "/" in (n or "") else _apelido(n or "")
    ls = []
    for r in rows[:4]:
        lab = _bonito(r.get("label")).split(" · ")
        onde = next((x for x in lab if x and not re.match(r"^(ATP|WTA|ITF|Challenger|FIP|P1|P2|M\d|W\d)", x)), lab[0] if lab else "").split(" – ")[0]
        rd = lab[-1].lower() if len(lab) > 1 and "final" in lab[-1].lower() else ""
        ls.append((f(r["name"]), ", ".join(x for x in (f"beat {f(r.get('opp'))}", " ".join(y for y in (onde, rd) if y)) if x), [tuple(x) for x in r["sets"]]))
    im = resultados(e, sp, [rows[0]["photo"]], day_label, "Results", ls, rows[0].get("credit"), SH)
    tags = _tag(rows[0].get("handle"), e, 560)
    n = len(ls)
    for i, r in enumerate(rows[:4]):
        if i:
            y = 1240 + 330 - (n - 1 - i) * ({2: 130, 3: 126, 4: 110}.get(n, 110) if e != "C" else {2: 270, 3: 250, 4: 214}.get(n, 214)) - (100 if e == "C" else 10)
            tags += _tag(r.get("handle"), e, y, 230)
    return im, tags


def st_watch(e, sp, day_label, matches):
    ms = matches[:3]
    if not ms or not all(m[s].get("photo") for m in ms for s in ("a", "b")):
        return None
    n, deep = len(ms), np.array(DEEP[sp], np.float32)
    a = np.zeros((SH, W, 3), np.float32) + deep
    bh = {1: 1180, 2: 620, 3: 418}[n]
    sl, topo, passo = (0.10 if e == "B" else 0.0), {"A": 316, "B": 292, "C": 330}[e], bh + (18 if e != "C" else 26)
    wd = W if e != "C" else 640
    for i, m in enumerate(ms):
        y0, ex = topo + i * passo, int(sl * wd)
        P, _ = lado_a_lado(m["a"]["photo"], m["b"]["photo"], bh + ex, Y=bh * 0.36 + ex / 2, alvo=bh * (0.34 if e != "C" else 0.30), lean=34, w=wd)
        y, x = _yx(bh + ex, wd)
        yt = ex - sl * x
        if e == "C":
            f_, q = 0 * y, np.clip(x / 170, 0, 1) ** 1.3 * np.ones_like(y)
        else:
            f_, q = np.clip((y - yt - bh * 0.40) / (bh * 0.5), 0, 1) * 0.95, np.clip(y - yt, 0, 1) * np.clip(yt + bh - y, 0, 1)
        P = P * (1 - f_[..., None]) + deep * f_[..., None]
        S = a[y0:y0 + bh + ex, W - wd:]
        S[:] = S * (1 - q[..., None]) + P * q[..., None]
    t = Tela(sp, a, None, SH, limpo=True)
    d, tags = t.d, []
    tx(d, MX - 3, 268, "On court today", "black", 72, tr=-0.035)
    tx(d, W - MX, 268, f"{_bonito(day_label)}, UTC", "bold", 29, ACC if e != "C" else t.soft, "r")
    nomes = lambda n_: [p.strip() for p in n_.split("/")] if "/" in n_ else [_apelido(n_)]
    for i, m in enumerate(ms):
        y0, hora = topo + i * passo, m.get("time") or "TBC"
        lab = [x.strip() for x in _bonito(m.get("label")).split("·")]
        lab = ", ".join([lab[0]] + [x.lower() if "final" in x.lower() else x for x in lab[1:]])
        if e == "C":
            z = _nz(d, hora, 172, 430)
            tx(d, MX - 8, y0 + 165, hora, "black", z, ACC, tr=-0.055)
            tx(d, MX, y0 + 208, lab, "med", 25, t.soft, maxw=390, mn=16)
            yy = y0 + 262
            for s in ("a", "b"):
                tx(d, MX, yy, " / ".join(nomes(m[s]["name"])), "bold", 44, CREAM, maxw=400, mn=24)
                yy += 54
            tags += _tag(m["a"].get("handle"), e, y0 + bh * 0.4, W * 0.55) + _tag(m["b"].get("handle"), e, y0 + bh * 0.4, W * 0.87)
            continue
        for s, x, al in (("a", MX, "l"), ("b", W - MX, "r")):
            y = y0 + bh + (sl * (W - (0 if s == "a" else W))) - 40
            ps = nomes(m[s]["name"])
            for k, p in enumerate(ps):
                tx(d, x, y - 16 - (len(ps) - 1 - k) * 42, p, "bold", 46 if len(ps) == 1 else 38, CREAM, al, maxw=320, mn=24)
            tags += _tag(m[s].get("handle"), e, y0 + bh * 0.4, W * (0.25 if s == "a" else 0.75))
        ym = y0 + bh + sl * W / 2
        tx(d, W / 2, ym - 56, hora, "black", 104, ACC, "c", tr=-0.045)
        tx(d, W / 2, ym - 18, lab, "med", 24, t.soft, "c", maxw=430 if any("/" in m[s]["name"] for s in "ab") else 520, mn=15)
    cr = _credito([m[s].get("credit") for m in ms for s in ("a", "b")])
    return t.fim(cr, topo + n * passo + (int(sl * W) if e == "B" else 0) + 22), tags


def st_spotlight(e, sp, c):
    if not c.get("photo"):
        return None
    ap = _apelido(c["name"])
    l1 = c["name"][:-len(ap)].strip() if len(ap) < len(c["name"]) else ""
    ls = c.get("last") or {}
    ult = f"last win {ls['sets']}" + (f" in {_bonito(ls.get('tournament'))}" if ls.get("tournament") else "") if ls.get("sets") else ""
    if c.get("rank"):
        num, cap = str(c["rank"]), "in the world" + (f", {ult}" if ult else "")
    elif c.get("record") and sum(c["record"]):
        num, cap = str(c["record"][0]), "wins in the matches we tracked"
    else:
        num, cap = f"{c.get('n') or 1:02d}", "in our Spotlight series"
    return numero(e, sp, [c["photo"]], f"Spotlight {c.get('n') or 1:02d}", num, l1, ap, cap, c.get("credit"), SH), _tag(c.get("handle"), e, 600)


# ---------------------------------------------------------------- carrosséis do ténis: "The week" e "Rising"
def _semana(wd):
    f = lambda x: x.strftime("%-d %b")
    return f"{f(wd['start'])} to {f(wd['end'])}"


def _jogo(r):
    import webapp
    w = r["winner"]
    g = r["games"]
    a, b = (g[0], g[1]) if w == 1 else (g[1], g[0])
    return r["p%d" % w], r["p%d" % (3 - w)], [(_num(x), _num(y)) for x, y in zip(a, b)], webapp.base_tournament(r.get("tournament", "")), webapp.classify(r)[3]


def _pontos(im, sport, i, n):
    """Pontos do carrossel, por baixo da marca."""
    d = ImageDraw.Draw(im)
    for k in range(n):
        x = MX + 6 + k * 22
        d.ellipse([x - 5, 98, x + 5, 108], fill=ACC if k == i else OFF[sport])
    return im


def convite(e, fp, tag, credit):
    """Último slide: seguir a conta."""
    t = fundo(e, "tennis", [fp], tag, H, (560, 960) if e == "A" else (1010, 0.5) if e == "B" else None)
    if e == "C":
        t.t(MX - 6, 960, "Follow", "black", 158, ACC, tr=-0.05)
        for i, p in enumerate(("@beyond100.tennis", "Tennis beyond", "the top 100")):
            t.t(MX, 1040 + i * 58, p, "bold" if i else "black", 42 if i else 46, t.soft if i else CREAM, maxw=480)
        t.t(MX, 1240, "beyond100tennis.com", "bold", 34, CREAM)
    else:
        t.t(MX - 6 if e == "A" else W - 46, 1090, "Follow", "black", 250, ACC, "l" if e == "A" else "r", -0.055)
        t.t(MX, 1182, "@beyond100.tennis", "black", 64, tr=TR)
        t.t(MX, 1244, "Tennis beyond the top 100, beyond100tennis.com", "bold", 34, t.soft, maxw=W - 2 * MX)
    return t.fim(credit)


def _jogo_da_semana(wd):
    """O jogo mais equilibrado da semana entre os que têm foto de um dos jogadores (nunca a foto de outra pessoa).
    Fica guardado em wd["closest"], para a legenda e as marcações falarem do mesmo jogo."""
    if "_foto_jogo" in wd:
        return wd["_foto_jogo"]
    import webapp
    tem = lambda r: any(_foto_de(r["p%d" % i]["name"])[0] for i in (r["winner"], 3 - r["winner"]))
    cand = []
    for r in wd["_rs"]:
        st = webapp.match_stats(r)
        if st and r.get("winner") in (1, 2) and (len(r["games"][0]) >= 3 or st[2]):
            cand.append((st[4], -st[3], r))
    cand.sort(key=lambda c: c[:2])
    esc = next((r for r in ([wd["closest"]] if wd.get("closest") else []) + [c[2] for c in cand] if tem(r)), None)
    wd["_foto_jogo"] = esc
    if esc:
        wd["closest"] = esc
    return esc


def semana(e, wd):
    """5 slides (o mesmo conteúdo de sempre): capa, campeões, jogo da semana, rankings ou números, convite."""
    import weekly_bento as wb
    fins = [_jogo(r) for r in wd["finals"]]
    ph = lambda nm: _foto_de(nm)
    com = [(j, ph(j[0]["name"])) for j in fins]
    com = [(j, p) for j, p in com if p[0]]
    dest = _jogo_da_semana(wd)
    alvo = _jogo(dest) if dest else None
    pa, pb = (ph(alvo[0]["name"]), ph(alvo[1]["name"])) if alvo else ((None, None), (None, None))
    capa = com[0][1] if com else pa if pa[0] else pb
    if not capa[0] or not alvo:
        return None                                                    # nada sai sem foto de jogador
    tag, s = _semana(wd), wd["stats"]
    out = [numero(e, "tennis", [capa[0]], tag, str(s["matches"]), "", "The week", f"matches, {wd['tournaments']} tournaments and {len(fins)} final{'s' if len(fins) != 1 else ''}", capa[1])]
    if fins:
        f2 = com[1][1] if len(com) > 1 else com[0][1] if com else capa
        ordem = [com[1][0]] if len(com) > 1 else [com[0][0]] if com else []
        linhas = [x for x in fins if x in ordem] + [x for x in fins if x not in ordem]
        nome = lambda j: f"{j[4]} {j[3]}" if j[4] and j[4] not in j[3] else j[3]
        out.append(resultados(e, "tennis", [f2[0]], tag, "Champions" if len(fins) > 1 else "Champion", [(_apelido(j[0]["name"]), f"beat {_apelido(j[1]['name'])}, {nome(j)}", j[2]) for j in linhas[:5]], f2[1]))
    else:
        import webapp
        ct = {}
        for r in wd["_rs"]:
            k = (webapp.base_tournament(r.get("tournament", "")), webapp.classify(r)[3])
            ct[k] = ct.get(k, 0) + 1
        ls = [_linha(n, t, g, hot=i == 0) for i, ((t, g), n) in enumerate(sorted(ct.items(), key=lambda kv: -kv[1])[:6])]
        out.append(lista(e, "tennis", capa[0], tag, ls[0]["l"], "Where the action was", "Matches by tournament", [ls], [], capa[1]))
    w, l, sets, tor, _g = alvo
    nota = "Match of the week"
    fs = [p[0] for p in (pa, pb) if p[0]]
    out.append(resultado(e, "tennis", fs, _etiqueta({"level": _g, "tournament": tor, "round": dest.get("round")}), [_apelido(w["name"])], [_apelido(l["name"])], sets, _credito([p[1] for p in (pa, pb) if p[0]]), nota))
    out.append(_semana_rankings(e, tag) or lista(e, "tennis", (pb if pb[0] else capa)[0], tag, str(s["three"]), "By the numbers", "This week in the matches we tracked",
                                                 [[_linha(s["three"], "third sets", hot=True), _linha(s["tb"], "tie-breaks"), _linha(s["comebacks"], "comebacks"), _linha(s["bagels"], "6-0 sets")]], [], (pb if pb[0] else capa)[1]))
    out.append(convite(e, capa[0], tag, capa[1]))
    return [_pontos(im, "tennis", i, len(out)) for i, im in enumerate(out)]


def _semana_rankings(e, tag):
    """Subidas oficiais da semana; None se não houver ranking recente ou foto."""
    try:
        import features
        cl = features.climbers(3)
        if not features.road_official():
            return None
    except Exception:
        return None
    cols, labs, foto_, num = [], [], None, ""
    for lg in ("atp", "wta"):
        xs = (cl.get(lg) or [])[:3]
        if xs:
            cols.append([_linha(f"+{x['prev'] - x['r']}", x["n"], f"No. {x['r']}", hot=i == 0) for i, x in enumerate(xs)])
            labs.append(lg.upper())
            if not foto_:
                fp, cr = _foto_de(xs[0]["n"])
                if fp:
                    foto_, num = (fp, cr), cols[-1][0]["l"]
    return lista(e, "tennis", foto_[0], tag, num, "Climbers of the week", "Official rankings, top 150", cols, labs, foto_[1]) if foto_ and cols else None


def rising(e, rs, tag, photo_fn, story=False):
    """Capa, um slide por jogador e convite. Só com foto licenciada (photo_fn devolve (caminho, crédito))."""
    fs = [photo_fn(x["slug"]) for x in rs]
    if not all(f[0] for f in fs):
        return None
    capa = trio(e, "tennis", [(f[0], f"+{x['rise']}", _apelido(x["name"])) for f, x in zip(fs, rs)], tag, "Rising this week", "Places gained in the ranking", _credito([f[1] for f in fs]), SH if story else H)
    if story:
        return [capa]
    out = [capa]
    for f, x in zip(fs, rs):
        ap = _apelido(x["name"])
        out.append(numero(e, "tennis", [f[0]], f"Rising, {tag}", f"+{x['rise']}" if e != "C" else str(x["rank_now"]), x["name"][:-len(ap)].strip(), ap,
                          f"places up, from No. {x['rank_before']} to No. {x['rank_now']}", f[1], de=str(x["rank_before"]) if e == "C" else None, extra=f"up {x['rise']} places"))
    out.append(convite(e, fs[0][0], tag, fs[0][1]))
    return [_pontos(im, "tennis", i, len(out)) for i, im in enumerate(out)]


def carrossel(fn, *a):
    """{layout: [slides]} com os layouts que as fotos permitem; o A tem de existir, senão {} (segue o desenho antigo)."""
    r = {}
    if not ativo():
        return r
    for e in ESTILOS:
        try:
            sl = fn(e, *a)
            if sl:
                r[e] = sl
        except Fora as x:
            print(f"Carrossel, layout {e}: {x}.")
        except Exception as x:
            print(f"Carrossel, layout {e} falhou:", type(x).__name__, x)
    return r if "A" in r else {}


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
    if not ativo() or not t or sets_abaixo(sets) < 2:
        return t
    t = re.sub(r"\b(down (?:a|one) set|(?:a|one) set down)\b", lambda m: "Two sets down" if m.group(0)[0].isupper() else "two sets down", t, flags=re.I)
    return t.replace("wins in three", "wins in five")
