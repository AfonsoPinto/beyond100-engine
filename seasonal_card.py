"""Cartão de época na página inicial (22/12/2026, Afonso escolheu "cartão de época na home").
Durante cada época do seasonal_calendar, o topo da home do ténis e do padel ganha um cartão grande: foto real de um jogador
(as que o site já usa) com as cores da época, título na letra da época e conteúdo verdadeiro tirado dos nossos resultados:
  Slam → jogadores fora do top 100 em prova (ESPN) · Namorados → sets a zero ("love sets") · Halloween → tie-breaks no set
  decisivo · Dia da Mulher → mais vitórias no circuito feminino · Páscoa → mais vitórias em terra · início de época → campeões
  · Wrapped → números do ano. No padel mostra o ranking (feminino no Dia da Mulher) com fotos.
Não muda títulos, URLs nem estrutura: é um bloco a mais na home. Fora das épocas devolve "" e a home fica igual."""
import datetime as dt
import html
import os
import shutil
from zoneinfo import ZoneInfo

import seasonal_calendar as SC

esc = html.escape
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = {"anton": "Anton.ttf", "serif": "DMSerifDisplay.ttf", "creep": "Creepster.ttf", "round": "Fredoka.ttf", "play": "PlayfairDisplay.ttf"}

# tema → (sombra, luz, destaque, fonte do título, kicker)
LOOK = {
    "ao": ("#06164a", "#46aaff", "#00c8ff", "anton", "GRAND SLAM · MELBOURNE"),
    "rg": ("#3c1408", "#eb8246", "#ff965a", "serif", "GRAND SLAM · PARIS"),
    "wim": ("#0a2812", "#bee6aa", "#c9a7ff", "serif", "GRAND SLAM · LONDON"),
    "uso": ("#061032", "#6eaaff", "#ffdc3c", "anton", "GRAND SLAM · NEW YORK"),
    "season": ("#0b2a1a", "#e1f596", "#d8ff3c", "anton", "DAY 1"),
    "wrap": ("#2a1a5a", "#ff4678", "#ffffff", "anton", "SEASON REVIEW"),
    "finals": ("#0e0a04", "#ffe296", "#ecc46e", "anton", "SEASON FINALE"),
    "women": ("#28063c", "#f0c8ff", "#cda5ff", "play", "8 MARCH"),
    "valentine": ("#3c0012", "#ffaab9", "#ff3c5a", "anton", "14 FEBRUARY"),
    "easter": ("#2e4a18", "#fffae6", "#ffe496", "round", "EASTER"),
    "halloween": ("#0a0402", "#ff9628", "#ff8014", "creep", "31 OCTOBER"),
    "xmas": ("#0a2a1c", "#f3e6c8", "#ff4b4b", "serif", "SEASON'S GREETINGS"),
    "ny": ("#0b1430", "#ffe9a8", "#f4c95d", "anton", "HAPPY NEW YEAR"),  # botão: texto branco
}
TITLE = {"valentine": "LOVE ALL.", "halloween": "HAPPY HALLOWEEN", "women": "Women's Day", "easter": "Happy Easter", "finals": "FINALS WEEK"}

CSS = """
.season{display:none}
@font-face{font-family:sx-anton;src:url(/fonts/display/Anton.ttf) format("truetype");font-display:swap}
@font-face{font-family:sx-serif;src:url(/fonts/display/DMSerifDisplay.ttf) format("truetype");font-display:swap}
@font-face{font-family:sx-creep;src:url(/fonts/display/Creepster.ttf) format("truetype");font-display:swap}
@font-face{font-family:sx-round;src:url(/fonts/display/Fredoka.ttf) format("truetype");font-display:swap}
@font-face{font-family:sx-play;src:url(/fonts/display/PlayfairDisplay.ttf) format("truetype");font-display:swap}
.sx{position:relative;overflow:hidden;border-radius:22px;margin:14px 0 18px;color:#fff;background:var(--d);min-height:300px;
 display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);isolation:isolate}
.sx-ph{position:absolute;inset:0 0 0 30%;z-index:-2;-webkit-mask-image:linear-gradient(90deg,transparent,#000 35%);mask-image:linear-gradient(90deg,transparent,#000 35%)}
.sx-ph img{width:100%;height:100%;object-fit:cover;object-position:50% 12%;filter:grayscale(1) contrast(1.15) brightness(1.05);display:block}
.sx-ph:after{content:"";position:absolute;inset:0;background:var(--l);mix-blend-mode:multiply}
.sx:before{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,var(--d) 30%,color-mix(in srgb,var(--d) 60%,transparent) 55%,transparent 85%)}
.sx:after{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;opacity:.18;
 background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='160' height='160' filter='url(%23n)'/%3E%3C/svg%3E")}
.sx-fx{position:absolute;inset:0;z-index:0;pointer-events:none;overflow:hidden}
.sx-fx i{position:absolute;top:-14px;border-radius:50%;background:#fff;opacity:.8;animation:sxf linear infinite}
.sx-fx.c i{border-radius:2px;width:7px!important;height:12px!important}
@keyframes sxf{to{transform:translateY(560px) translateX(30px) rotate(300deg)}}
@media(prefers-reduced-motion:reduce){.sx-fx i{animation:none;display:none}}
.sx-orn{display:flex;gap:14px;flex-wrap:wrap;margin-top:4px}
.sx-orn a{position:relative;display:flex;flex-direction:column;align-items:center;gap:6px;text-decoration:none;color:#fff;width:96px}
.sx-orn a:before{content:"";width:2px;height:18px;background:color-mix(in srgb,var(--a) 70%,#fff);display:block}
.sx-orn img{width:84px;height:84px;border-radius:50%;object-fit:cover;border:4px solid var(--a);box-shadow:0 0 0 3px rgba(255,255,255,.18),0 10px 24px rgba(0,0,0,.45);margin-top:-2px}
.sx-orn a:nth-child(even) img{border-color:#f3d27a}
.sx-orn b{font:700 12px/1.15 Inter,system-ui,sans-serif;text-align:center}.sx-orn small{font:600 11px/1.2 Inter,system-ui,sans-serif;color:var(--a);text-align:center}
.sx.big{min-height:440px}.sx.big .sx-t{font-size:clamp(56px,8.4vw,120px)}
.sx-tx{position:relative;z-index:1;padding:26px 28px 22px;display:flex;flex-direction:column;gap:10px;min-width:0}
.sx-k{align-self:flex-start;background:var(--a);color:var(--d);font:800 12px/1 Inter,system-ui,sans-serif;letter-spacing:.08em;padding:7px 12px;border-radius:99px}
.sx-t{font-size:clamp(44px,6.4vw,84px);line-height:.92;margin:4px 0 0;text-wrap:balance;letter-spacing:.005em}
.sx-t em{font-style:normal;color:var(--a)}
.f-anton{font-family:sx-anton,Impact,"Arial Narrow",sans-serif;text-transform:uppercase}
.f-serif{font-family:sx-serif,Georgia,serif}.f-creep{font-family:sx-creep,Impact,sans-serif}
.f-round{font-family:sx-round,"Arial Rounded MT Bold",system-ui,sans-serif;font-weight:700}.f-play{font-family:sx-play,Georgia,serif;font-weight:800}
.sx-s{font:500 15px/1.45 Inter,system-ui,sans-serif;opacity:.92;max-width:46ch;margin:0}
.sx-big{display:flex;align-items:baseline;gap:10px;margin-top:2px}
.sx-big b{font:400 46px/1 sx-anton,Impact,sans-serif;color:var(--a)}.sx-big span{font:600 14px/1.3 Inter,system-ui,sans-serif;opacity:.9}
.sx-ps{display:flex;gap:10px;flex-wrap:wrap;margin-top:auto;padding-top:6px}
.sx-p{display:flex;align-items:center;gap:9px;background:rgba(0,0,0,.38);backdrop-filter:blur(6px);border:1px solid color-mix(in srgb,var(--a) 55%,transparent);
 border-radius:14px;padding:6px 12px 6px 6px;color:#fff;text-decoration:none;min-width:0}
.sx-p img,.sx-p i{width:38px;height:38px;border-radius:10px;object-fit:cover;flex:none;background:var(--a)}
.sx-p b{display:block;font:700 13px/1.15 Inter,system-ui,sans-serif;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:150px}
.sx-p small{display:block;font:600 11px/1.2 Inter,system-ui,sans-serif;color:var(--a)}
.sx-cta{display:flex;gap:10px;flex-wrap:wrap}
.sx-cta a{font:700 13px/1 Inter,system-ui,sans-serif;padding:10px 14px;border-radius:99px;text-decoration:none;color:var(--d);background:var(--a)}
.sx-cta a+a{background:transparent;color:#fff;border:1px solid rgba(255,255,255,.5)}
@media(max-width:720px){.sx{grid-template-columns:1fr;min-height:0}.sx-ph{inset:0 0 auto 0;height:230px;-webkit-mask-image:linear-gradient(180deg,#000 60%,transparent);mask-image:linear-gradient(180deg,#000 60%,transparent)}
 .sx:before{background:linear-gradient(180deg,transparent 0,color-mix(in srgb,var(--d) 40%,transparent) 120px,var(--d) 235px)}
 .sx-tx{padding:150px 18px 18px}.sx-t{font-size:clamp(40px,12vw,60px)}.sx-p b{max-width:110px}}
"""


def copy_fonts(out_dir):
    """Copia as fontes (SIL OFL) para o site, só se ainda não estiverem lá."""
    dst = os.path.join(out_dir, "fonts", "display"); os.makedirs(dst, exist_ok=True)
    for f in list(FONTS.values()) + ["OFL.txt"]:
        s = os.path.join(HERE, "fonts", "display", f)
        if os.path.exists(s) and not os.path.exists(os.path.join(dst, f)):
            shutil.copyfile(s, os.path.join(dst, f))


def _today(today):
    return today or dt.datetime.now(ZoneInfo("Europe/Lisbon")).date()


def _theme(e):
    return e[0].split("-")[1] if e[8] == "slam" else e[8]


def _wrap(e, kicker, title, sub, big, people, cta, photo, theme):
    if theme in ("xmas", "ny"):
        return _festive(e, kicker, title, sub, big, people, cta, photo, theme)
    if os.environ.get("SEASON_CARD_BIG") != "1":                      # 22/12: tamanho médio em todas as épocas (Afonso)
        return _mid(e, kicker, title, sub, big, people, cta, theme)
    d, l, a, fnt, _k = LOOK.get(theme, LOOK["season"])
    ph = f'<div class="sx-ph"><img src="{esc(photo)}" alt="" loading="eager" decoding="async"></div>' if photo else ""
    bg = f"<div class=\"sx-big\"><b>{esc(big[0])}</b><span>{esc(big[1])}</span></div>" if big else ""
    ps = "".join(f'<a class="sx-p" href="{esc(p["href"])}">{f"<img src={chr(34)}{esc(p["img"])}{chr(34)} alt={chr(34)}{chr(34)} loading=lazy>" if p.get("img") else "<i></i>"}'
                 f'<span><b>{esc(p["name"])}</b><small>{esc(p["stat"])}</small></span></a>' for p in [q for q in people if q.get("img")][:4])
    ct = "".join(f'<a href="{esc(h)}"{" rel=noopener" if h.startswith("http") else ""}>{esc(t)}</a>' for t, h in cta)
    return (f'<style>{CSS}</style><section class="sx" style="--d:{d};--l:{l};--a:{a}" aria-label="{esc(e[4].title())}">{ph}'
            f'<div class="sx-tx"><span class="sx-k">{esc(kicker)}</span><h2 class="sx-t f-{fnt}">{title}</h2><p class="sx-s">{esc(sub)}</p>'
            f'{bg}<div class="sx-ps">{ps}</div><div class="sx-cta">{ct}</div></div></section>')


def _festive(e, kicker, title, sub, big, people, cta, photo, theme):
    """Natal e Ano Novo (22/12, Afonso: a faixa era pouco e o cartão grande demais): faixa média, com neve ou confetes,
    título em letra grande e os jogadores pendurados como bolas de Natal, sem foto de fundo nem textos longos."""
    d, l, a, fnt, _k = LOOK[theme]
    cols = ["#ffffff"] if theme == "xmas" else ["#f4c95d", "#ff5c8a", "#5ce1e6", "#ffffff"]
    fx = "".join(f'<i style="left:{(k * 41) % 100}%;width:{3 + k % 3}px;height:{3 + k % 3}px;background:{cols[k % len(cols)]};'
                 f'animation-duration:{6 + (k * 7) % 9}s;animation-delay:-{(k * 1.7) % 9:.1f}s"></i>' for k in range(22))
    orn = "".join(f'<a href="{esc(p["href"])}" title="{esc(p["name"])} · {esc(p["stat"])}"><img src="{esc(p["img"])}" alt="{esc(p["name"])}" loading="lazy"></a>'
                  for p in [q for q in people if q.get("img")][:5])
    line = {"xmas": "From everyone at {who}. See you in {y}.", "ny": "{y}: the names we think break through."}[theme]
    who = "Beyond Padel" if "padel" in cta[0][1] else "Beyond100"
    yr = e[0].split("-")[1]; y = str(int(yr) + 1) if theme == "xmas" else yr
    return (f'<style>{CSS}{MID}</style><section class="sxm" style="--d:{d};--a:{a}" aria-label="{esc(e[4].title())}">'
            f'<div class="sx-fx{" c" if theme == "ny" else ""}">{fx}</div>'
            f'<div class="sxm-t"><h2 class="f-{fnt}">{title}</h2><p>{esc(line.format(who=who, y=y))}</p></div>'
            f'<div class="sxm-o">{orn}</div><a class="sxm-b" href="{esc(cta[0][1])}" rel="noopener"{' style="color:#0b1430"' if theme == "ny" else ""}>{esc(cta[0][0])}</a></section>')


def _mid(e, kicker, title, sub, big, people, cta, theme):
    d, l, a, fnt, _k = LOOK.get(theme, LOOK["season"])
    line = f"{big[0]} {big[1]}." if big else (e[5] if len(e[5]) < 90 else sub.split(".")[0] + ".")
    orn = "".join(f'<a href="{esc(p["href"])}" title="{esc(p["name"])} · {esc(p["stat"])}"><img src="{esc(p["img"])}" alt="{esc(p["name"])}" loading="lazy"></a>'
                  for p in [q for q in people if q.get("img")][:5])
    ink = "#fff" if theme in ("valentine", "xmas") else d
    return (f'<style>{CSS}{MID}</style><section class="sxm flat" style="--d:{d};--a:{a}" aria-label="{esc(e[4].title())}">'
            f'<div class="sxm-t"><span class="sxm-k">{esc(kicker)}</span><h2 class="f-{fnt}">{title}</h2><p>{esc(line)}</p></div>'
            f'<div class="sxm-o">{orn}</div><a class="sxm-b" href="{esc(cta[0][1])}" rel="noopener" style="color:{ink}">{esc(cta[0][0])}</a></section>')


MID = """
.sxm{position:relative;overflow:hidden;border-radius:18px;margin:12px 0 16px;padding:16px 22px;background:radial-gradient(120% 140% at 0 0,color-mix(in srgb,var(--d) 70%,#2a5a3e),var(--d));
 color:#fff;display:flex;align-items:center;gap:18px 24px;flex-wrap:wrap;isolation:isolate}
.sxm .sx-fx{z-index:-1}.sxm .sx-fx i{animation-name:sxm}@keyframes sxm{to{transform:translateY(200px) translateX(20px) rotate(300deg)}}
.sxm.flat .sxm-o a:before{display:none}.sxm.flat .sxm-o a:nth-child(odd){margin-top:0}
.sxm-k{display:inline-block;font:800 11px/1 Inter,system-ui,sans-serif;letter-spacing:.08em;color:var(--a);margin-bottom:6px}
.sxm-t{min-width:0}.sxm-t h2{margin:0;font-size:clamp(32px,4.2vw,46px);line-height:1}.sxm-t h2 em{font-style:normal;color:var(--a)}
.sxm-t p{margin:4px 0 0;font:600 14px/1.35 Inter,system-ui,sans-serif;opacity:.9}
.sxm-o{display:flex;gap:10px;margin-left:auto}
.sxm-o a{display:flex;flex-direction:column;align-items:center;text-decoration:none}
.sxm-o a:before{content:"";width:2px;height:14px;background:rgba(255,255,255,.55)}
.sxm-o img{width:54px;height:54px;border-radius:50%;object-fit:cover;border:3px solid var(--a);box-shadow:0 6px 16px rgba(0,0,0,.4)}
.sxm-o a:nth-child(even) img{border-color:#f3d27a}.sxm-o a:nth-child(odd){margin-top:-8px}
.sxm-b{font:800 13px/1 Inter,system-ui,sans-serif;padding:11px 15px;border-radius:99px;background:var(--a);color:#fff;text-decoration:none;white-space:nowrap}
@media(max-width:720px){.sxm{padding:14px 16px}.sxm-o{margin-left:0}.sxm-o img{width:46px;height:46px}.sxm-b{width:100%;text-align:center}}
"""


def _festive_event(today):
    import seasonal
    kind, year = seasonal.season(today)
    if not kind:
        return None
    if kind == "xmas":
        return (f"xmas-{year}", today, today, ("tennis", "padel"), "MERRY CHRISTMAS", "", "", "", "xmas"), year
    return (f"ny-{year}", today, today, ("tennis", "padel"), "HAPPY NEW YEAR", "", "", "", "ny"), year


def _year_finals(year):
    """Campeões do ano no arquivo (archive.json): [(nome, torneio, data)] mais recentes primeiro."""
    import json
    try:
        A = json.load(open("archive.json", encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = [((m.get("p%d" % m["winner"]) or {}).get("name"), m.get("tournament"), m.get("date")) for m in A
           if str(m.get("date", "")).startswith(str(year)) and (m.get("round") or "").lower() == "final" and m.get("winner") in (1, 2)
           and "Doubles" not in (m.get("tournament") or "")]
    return sorted([o for o in out if o[0] and "/" not in o[0]], key=lambda o: o[2] or "", reverse=True)


# ───────────────────────────── ténis ─────────────────────────────
def _singles(results):
    return [r for r in results if "/" not in (r.get("p1") or {}).get("name", "/") and r.get("winner") in (1, 2) and r.get("games")]


def _beyond(r, k):
    """Só conta jogadores fora do top 100 (é o nosso foco; o ranking vem no próprio resultado)."""
    rk = (r.get(k) or {}).get("rank")
    return not (isinstance(rk, int) and rk <= 100)


def _sets(r):
    g = r["games"]
    return list(zip(g[0], g[1])) if len(g) == 2 else []


def tennis(results, today=None, ig="https://www.instagram.com/beyond100.tennis/"):
    today = _today(today); e = SC.current(today, "tennis")
    import webapp
    if not e:
        fe = _festive_event(today)
        if not fe:
            return ""
        return _tennis_festive(fe[0], fe[1], results, today, ig, webapp)
    theme = _theme(e); S = _singles(results)
    pic = lambda n: f"/img/big/{webapp.slugify(n)}.jpg" if webapp.slugify(n) in webapp.AVATARS else ""
    small = lambda n: f"/img/{webapp.slugify(n)}.jpg" if webapp.slugify(n) in webapp.AVATARS else ""
    href = lambda n: f"/p/{webapp.slugify(n)}.html"

    def top(counter, label, need_photo_first=True):
        rows = sorted(counter.items(), key=lambda kv: -kv[1])[:40]
        rows.sort(key=lambda kv: (-kv[1], not small(kv[0])))
        out = [{"name": n, "stat": label(v), "href": href(n), "img": small(n)} for n, v in rows]
        with_ph = [p for p in out if p["img"]]                       # quem tem foto vem primeiro (a foto principal sai daí)
        return with_ph[:4]

    from collections import Counter
    C, big, sub, title = Counter(), None, e[5], esc(TITLE.get(theme, e[4]))
    if theme == "valentine":
        n = 0
        for r in S:
            for a, b in _sets(r):
                if {a, b} == {6, 0}:
                    n += 1
                    if _beyond(r, "p1" if a == 6 else "p2"): C[r["p1" if a == 6 else "p2"]["name"]] += 1
        big = (f"{n:,}", "love sets (6-0) in the last weeks on our tours"); title = "LOVE <em>ALL.</em>"
        sub = "In tennis, love means zero. The only score where nobody loses... except in these sets."
        people = top(C, lambda v: f"{v} love set{'s' * (v != 1)}")
    elif theme == "halloween":
        n = 0
        for r in S:
            st = _sets(r)
            if len(st) == 3 and sorted(st[-1]) == [6, 7]:
                n += 1; (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
        big = (f"{n:,}", "matches decided by a final-set tiebreak"); title = "HAPPY <em>HALLOWEEN</em>"
        sub = "The scariest thing on tour. These players survived it."
        people = top(C, lambda v: f"{v} decider{'s' * (v != 1)} won")
    elif theme == "women":
        for r in S:
            if r.get("gender") == "women":
                (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
        big = (f"{sum(C.values()):,}", "women's matches covered in the last weeks"); title = "Women's <em>Day</em>"
        people = top(C, lambda v: f"{v} wins")
    elif theme == "easter":
        for r in S:
            if r.get("surface") == "clay":
                (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
        big = (f"{sum(C.values()):,}", "matches on clay so far"); title = "Happy <em>Easter</em>"
        sub = "Enjoy the break. The clay swing is here: these are the best on dirt."
        people = top(C, lambda v: f"{v} clay wins")
    elif theme == "season":
        fin = [r for r in S if (r.get("round") or "").lower() == "final" and r.get("date", "") >= f"{today.year}-01-01"]
        for r in fin:
            (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
        title = f"THE {today.year} SEASON <em>IS ON</em>"
        big = (f"{len(fin)}", f"titles decided in {today.year}") if fin else None
        people = top(C, lambda v: "Champion" if v == 1 else f"{v} titles")
        if not people:
            for r in S:
                (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
            people = top(C, lambda v: f"{v} wins, last weeks")
    elif theme == "wrap":
        yr = [r for r in S if r.get("date", "").startswith(str(today.year))]
        for r in yr:
            (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
        title = f"{today.year}, <em>WRAPPED</em>"; big = (f"{len(yr):,}", f"singles matches in {today.year}")
        people = top(C, lambda v: f"{v} wins")
    else:                                                             # Grand Slam
        name = e[6].title().replace("Us Open", "US Open")
        try:
            import espn_sync
            d = espn_sync.data(); rk = espn_sync.rank_lookup()
        except Exception:
            d, rk = {}, (lambda n, lg: None)
        evs = {x["eid"] for x in d.get("events", []) if name.split()[0].lower() in (x.get("name") or "").lower()}
        alive, out = {}, set()
        for m in d.get("matches", []):
            if m.get("eid") not in evs:
                continue
            for i, p in enumerate(m.get("p") or []):
                n = p.get("n"); r_ = rk(n, m.get("lg")) if n else None
                if not n or not r_ or r_ <= 100:
                    continue
                if m.get("done") and m.get("w") and m["w"] != i + 1:
                    out.add(n)
                alive.setdefault(n, (r_, ("Q · " if m.get("q") else "") + (m.get("rr") or "")))
        still = {n: v for n, v in alive.items() if n not in out}
        title = esc(name.upper()) if theme in ("ao", "uso") else esc(name)
        if theme in ("ao", "uso"):
            a, b = name.upper().rsplit(" ", 1); title = f"{esc(a)} <em>{esc(b)}</em>"
        if alive:
            big = (f"{len(still)}", "players from beyond the top 100 still in the draw")
            people = sorted(({"name": n, "stat": f"No. {v[0]} · {v[1]}", "href": href(n), "img": small(n)} for n, v in (still or alive).items()),
                            key=lambda p: (not p["img"], p["stat"]))[:4]
        else:
            for r in S:
                if (r.get("date") or "") >= (today - dt.timedelta(days=60)).isoformat():
                    (_beyond(r, "p%d" % r["winner"]) and C.update([r["p%d" % r["winner"]]["name"]]))
            sub = f"From qualifying to the final, we follow the players beyond the top 100 at {e[5].split(' at ')[-1].rstrip('.')}. In form going in:"
            people = top(C, lambda v: f"{v} wins, last 60 days")
    if not people:
        return ""
    import zlib
    cands = [pic(p["name"]) for p in people if pic(p["name"])]          # a foto grande roda entre os jogadores do cartão
    photo = cands[zlib.crc32(e[0].encode()) % len(cands)] if cands else ""
    if not photo:
        return ""                                                     # regra: nada sem foto de jogador
    kicker = LOOK.get(theme, LOOK["season"])[4]
    if theme == "season":
        kicker = f"DAY {(today - e[1]).days + 1}"
    return _wrap(e, kicker, title, sub, big, people, [("Follow on Instagram →", ig), ("Latest results", "/results.html")], photo, theme)


def _tennis_festive(e, year, results, today, ig, webapp):
    import webapp as W, zlib
    small = lambda n: f"/img/{W.slugify(n)}.jpg" if W.slugify(n) in W.AVATARS else ""
    pic = lambda n: f"/img/big/{W.slugify(n)}.jpg" if W.slugify(n) in W.AVATARS else ""
    seen, people = set(), []
    if e[8] == "xmas":
        fin = _year_finals(year)
        for n, t, _d in fin:
            if n in seen or not small(n):
                continue
            seen.add(n); people.append({"name": n, "stat": "Champion · " + W.base_tournament(t or "").split("(")[0].split(",")[0].strip(), "href": f"/p/{W.slugify(n)}.html", "img": small(n)})
        title = "Merry <em>Christmas</em>"
        sub = "From everyone at Beyond100. Thank you for following the players beyond the top 100 this season. Rest up: the 2027 season is close."
        big = (f"{len(fin)}", f"titles we covered in {year}") if fin else None
        cta = [("Follow on Instagram →", ig), ("This week", "/week/")]
    else:
        try:
            import json
            wl = json.load(open(os.path.join(HERE, "especiais", f"ny-{year}.json"), encoding="utf-8"))
            names = [x.get("name") for x in (wl.get("tennis") or [])] if isinstance(wl, dict) else []
        except (OSError, ValueError):
            names = []
        if not names:                                                 # sem a Wishlist: quem chega em melhor forma
            from collections import Counter
            C = Counter()
            for r in _singles(results):
                if _beyond(r, "p%d" % r["winner"]):
                    C[r["p%d" % r["winner"]]["name"]] += 1
            names = [n for n, _ in C.most_common(40)]
        for n in names:
            if n and n not in seen and small(n):
                seen.add(n); people.append({"name": n, "stat": f"Wishlist {year}", "href": f"/p/{W.slugify(n)}.html", "img": small(n)})
        title = f"HAPPY <em>{year}</em>"
        sub = f"The {year} Wishlist: the names beyond the top 100 we think break through this year."
        big = None
        cta = [("Follow on Instagram →", ig), ("Latest results", "/results.html")]
    if not people:
        return ""
    cands = [pic(p["name"]) for p in people[:5] if pic(p["name"])]
    photo = cands[zlib.crc32(e[0].encode()) % len(cands)] if cands else ""
    return _wrap(e, LOOK[e[8]][4], title, sub, big, people, cta, photo, e[8]) if photo else ""


# ───────────────────────────── padel ─────────────────────────────
def padel(ranks, has_photo, ppath, today=None, ig="https://www.instagram.com/beyond100.padel/"):
    """ranks: {"men": {"rows": [...]}, "women": {...}} como em padel/site.py."""
    today = _today(today); e = SC.current(today, "padel")
    if not e:
        fe = _festive_event(today)
        if not fe:
            return ""
        e = fe[0]
    theme = _theme(e)
    cat = "women" if theme == "women" else None
    rows = []
    for c in ([cat] if cat else ["women", "men"]):
        rows += [dict(r, _c=c) for r in ((ranks.get(c) or {}).get("rows") or [])[:16]]
    if not cat:                                                       # alterna mulheres e homens
        w = [r for r in rows if r["_c"] == "women"]; m = [r for r in rows if r["_c"] == "men"]
        rows = [x for pair in zip(w, m) for x in pair]
    people = [{"name": r.get("name") or "", "stat": f"No. {r.get('ranking')} · {'Women' if r['_c'] == 'women' else 'Men'}",
               "href": ppath({"id": r.get("id"), "name": r.get("name")}), "img": f"/padel/img/{r.get('id')}-s.jpg" if has_photo(r.get("id")) else ""}
              for r in rows]
    people = [p for p in people if p["img"]] + [p for p in people if not p["img"]]
    photo = next((f"/padel/img/{r.get('id')}.jpg" for r in rows if has_photo(r.get("id"))), "")
    if not photo:
        return ""
    yr = today.year + 1 if today.month == 12 and theme == "ny" else today.year
    title = {"xmas": "Merry <em>Christmas</em>", "ny": f"HAPPY <em>{yr}</em>", "season": f"THE {today.year} SEASON <em>IS ON</em>", "finals": "FINALS <em>WEEK</em>", "valentine": "LOVE <em>ALL.</em>",
             "women": "Women's <em>Day</em>", "easter": "Happy <em>Easter</em>", "halloween": "HAPPY <em>HALLOWEEN</em>"}.get(theme, esc(e[4]))
    sub = {"xmas": "From everyone at Beyond Padel. Thank you for following Premier Padel and the FIP Tour with us. See you in 2027.",
           "ny": f"A new season of Premier Padel and the FIP Tour starts soon. These are the names to follow in {yr}.",
           "valentine": "Padel scores like tennis: love means zero. Here's to the best partnerships on court.",
           "women": "Celebrating the women of the tour. The current top of the ranking:",
           "finals": "The best pairs of the year, one last time. Who gets there:"}.get(theme, e[5])
    kicker = LOOK.get(theme, LOOK["season"])[4] if theme != "season" else f"DAY {(today - e[1]).days + 1}"
    cta = [("Follow on Instagram →", ig), ("Race to the Finals" if theme == "finals" else "Rankings", "/padel/race.html" if theme == "finals" else "/padel/rankings.html")]
    return _wrap(e, kicker, title, sub, None, people, cta, photo, theme)
