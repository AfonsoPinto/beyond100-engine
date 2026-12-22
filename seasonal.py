"""Faixa sazonal no site (22/12/2026, Afonso: "o site também deve ter algo alusivo ao Natal e depois ao Ano Novo,
atualizado e alterado automaticamente"). Liga e desliga sozinha pela data de Lisboa no momento em que o site é gerado
(o site é refeito de hora a hora). Não muda títulos, URLs nem estrutura: é uma faixa fina por baixo do menu.
  Natal:    20/12 – 26/12   Ano Novo: 27/12 – 03/01   (todos os anos)"""
import datetime as dt
from zoneinfo import ZoneInfo

IG = {"tennis": "https://www.instagram.com/beyond100.tennis/", "padel": "https://www.instagram.com/beyond100.padel/"}


def season(today=None):
    d = today or dt.datetime.now(ZoneInfo("Europe/Lisbon")).date()
    if (d.month == 12 and 20 <= d.day <= 26):
        return "xmas", d.year
    if (d.month == 12 and d.day >= 27) or (d.month == 1 and d.day <= 3):
        return "ny", d.year + 1 if d.month == 12 else d.year
    return None, None


CSS = """.season{position:relative;overflow:hidden;margin:10px 0 4px;border-radius:14px;padding:12px 16px;display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;
background:linear-gradient(100deg,var(--season-a,#0e3a2d),var(--season-b,#08221a));color:#f7f2e6;font-weight:600;font-size:14px;line-height:1.35}
.season b{color:#d9f23d;font-weight:800;letter-spacing:.02em}.season a{color:#08221a;background:#d9f23d;border-radius:999px;padding:6px 12px;font-weight:800;text-decoration:none;white-space:nowrap}
.season i{position:absolute;top:-10px;width:5px;height:5px;border-radius:50%;background:#f7f2e6;opacity:.55;animation:sfall 7s linear infinite}
.season.ny i{width:7px;height:3px;border-radius:1px;background:#e9cd8c}
@keyframes sfall{to{transform:translateY(90px) rotate(200deg)}}
@media (prefers-reduced-motion:reduce){.season i{animation:none;display:none}}
.season-padel{--season-a:#0e3456;--season-b:#06182c}.season-padel a{color:#06182c}"""


THEME = {   # época → (fundo, destaque, texto do botão)
    "ao": ("linear-gradient(90deg,#06164a,#0a3a8c)", "#00c8ff", "#04122e"),
    "rg": ("linear-gradient(90deg,#3c1408,#8a3a14)", "#ff965a", "#2a0e04"),
    "wim": ("linear-gradient(90deg,#0a2812,#1d4d26)", "#c9a7ff", "#160a2a"),
    "uso": ("linear-gradient(90deg,#061032,#14307a)", "#ffdc3c", "#0a1030"),
    "season": (None, None, None),
    "wrap": ("linear-gradient(90deg,#ff4678,#5a3cff,#14c8a0)", "#ffffff", "#2a1a5a"),
    "finals": ("linear-gradient(90deg,#0e0a04,#3a2c10)", "#ecc46e", "#1a1204"),
    "women": ("linear-gradient(90deg,#28063c,#4a1470)", "#cda5ff", "#22063a"),
    "valentine": ("linear-gradient(90deg,#3c0012,#7a0a2a)", "#ff3c5a", "#ffffff"),
    "easter": ("linear-gradient(90deg,#2e4a18,#5a7a2a)", "#ffe496", "#2a3a10"),
    "halloween": ("linear-gradient(90deg,#0a0402,#4a2006)", "#ff8014", "#140600"),
}


def banner(sport="tennis", today=None):
    kind, year = season(today)
    if not kind:
        import seasonal_calendar as SC                                # 22/12/2026: outras épocas (Slams, início/fim de época, datas festivas)
        e = SC.current(today or dt.datetime.now(ZoneInfo("Europe/Lisbon")).date(), sport)
        if not e:
            return ""
        dots = "".join(f'<i style="left:{(k * 37) % 100}%;animation-delay:-{(k * 1.3) % 7:.1f}s"></i>' for k in range(10))
        cls = "season ny" + (" season-padel" if sport == "padel" else "")
        theme = e[8] if e[8] != "slam" else e[0].split("-")[1]          # cores de cada época, iguais às das stories
        bg, acc, ink = THEME.get(theme, (None, None, None))
        st = f' style="background:{bg};--acc:{acc}"' if bg else ""
        bst = f' style="color:{acc}"' if acc else ""
        ast = f' style="background:{acc};color:{ink}"' if acc else ""
        return f'<style>{CSS}</style><div class="{cls}" role="note"{st}>{dots}<span><b{bst}>{e[4]}</b> &nbsp;{e[5]}</span><a href="{IG[sport]}" rel="noopener"{ast}>Follow on Instagram →</a></div>'
    dots = "".join(f'<i style="left:{(k * 37) % 100}%;animation-delay:-{(k * 1.3) % 7:.1f}s"></i>' for k in range(14))
    who = "Beyond100" if sport == "tennis" else "Beyond Padel"
    if kind == "xmas":
        msg = f"<b>MERRY CHRISTMAS</b> &nbsp;from everyone at {who}. Rest up, the {year + 1} season is close."
    else:
        msg = f"<b>HAPPY {year}</b> &nbsp;The {year} Wishlist: the names we think break through this year."
    cls = "season" + (" ny" if kind == "ny" else "") + (" season-padel" if sport == "padel" else "")
    return f'<style>{CSS}</style><div class="{cls}" role="note">{dots}<span>{msg}</span><a href="{IG[sport]}" rel="noopener">Follow on Instagram →</a></div>'


if __name__ == "__main__":
    for d in (dt.date(2026, 12, 19), dt.date(2026, 12, 24), dt.date(2026, 12, 31), dt.date(2027, 1, 4)):
        print(d, season(d))
