"""Calendário das épocas sazonais (22/12/2026, Afonso: "há mais épocas sazonais" → Grand Slams, início e fim de época,
Dia da Mulher, datas festivas). Tudo calculado pela data, todos os anos. Cada época tem:
  - faixa no site (texto curto) durante o intervalo [início, fim];
  - story automática no 1.º dia, a partir das 18h (Lisboa), por conta ("tennis"/"padel"), só com fotos reais.
As datas dos Grand Slams são aproximadas pelas regras habituais do calendário (qualifying incluído)."""
import datetime as dt

D = dt.date


def easter(y):
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451; mo = (h + l - 7 * m + 114) // 31; da = (h + l - 7 * m + 114) % 31 + 1
    return D(y, mo, da)


def _nth_weekday(y, m, wd, n):                       # n-ésimo dia da semana wd (0=seg) do mês; n<0 conta do fim
    if n > 0:
        d = D(y, m, 1); d += dt.timedelta((wd - d.weekday()) % 7); return d + dt.timedelta(7 * (n - 1))
    d = D(y, m + 1, 1) - dt.timedelta(1) if m < 12 else D(y, 12, 31)
    d -= dt.timedelta((d.weekday() - wd) % 7); return d + dt.timedelta(7 * (n + 1))


def events(y):
    """[(id, início, fim, contas, título da faixa, texto da faixa, título da story, subtítulo da story, tema)]"""
    ao = _nth_weekday(y, 1, 0, 2) + dt.timedelta(7)                 # AO: começa ~3.ª segunda de janeiro
    rg = _nth_weekday(y, 5, 6, -1) - dt.timedelta(7)                  # RG: penúltimo/último domingo de maio (~24–30)
    if rg.day < 22: rg += dt.timedelta(7)
    wim = _nth_weekday(y, 6, 0, -1)                                   # Wimbledon: última segunda de junho (24–30)
    uso = _nth_weekday(y, 8, 0, -1)                                    # USO: última segunda de agosto
    ev = []
    for sid, name, start in (("ao", "the Australian Open", ao), ("rg", "Roland Garros", rg), ("wim", "Wimbledon", wim), ("uso", "the US Open", uso)):
        q = start - dt.timedelta(7); nm = name.replace("the ", "")
        ev.append((f"slam-{sid}-{y}", q, start + dt.timedelta(13), ("tennis",), f"{nm.upper()} IS ON",
                   f"From qualifying to the final: the players beyond the top 100 at {name}.",
                   nm.upper(), "Slam week. Follow the players beyond the top 100.", "slam"))
    ev += [
        (f"season-{y}", D(y, 1, 2), D(y, 1, 9), ("tennis",), f"THE {y} SEASON IS ON", "Challenger, ITF and WTA 125: every result, every day.",
         f"{y}", "The new season starts now.", "season"),
        (f"season-padel-{y}", D(y, 2, 15), D(y, 2, 22), ("padel",), f"THE {y} SEASON IS ON", "Premier Padel and the FIP Tour are back.",
         f"{y}", "The new season starts now.", "season"),
        (f"wrap-{y}", D(y, 11, 24), D(y, 11, 30), ("tennis",), f"{y}, WRAPPED", "The season beyond the top 100, in review.",
         "WRAPPED", f"The {y} season in review.", "wrap"),
        (f"finals-padel-{y}", D(y, 12, 7), D(y, 12, 14), ("padel",), "FINALS WEEK", "The best pairs of the year, one last time.",
         "FINALS", "The best pairs of the year, one last time.", "finals"),
        (f"women-{y}", D(y, 3, 8), D(y, 3, 8), ("tennis", "padel"), "INTERNATIONAL WOMEN'S DAY", "Celebrating the women of the tour.",
         "WOMEN'S DAY", "Celebrating the women of the tour.", "women"),
        (f"valentine-{y}", D(y, 2, 14), D(y, 2, 14), ("tennis", "padel"), "HAPPY VALENTINE'S DAY", "Love all: the only score where nobody loses.",
         "VALENTINE'S", "To the best partnerships on court.", "valentine"),
        (f"easter-{y}", easter(y), easter(y) + dt.timedelta(1), ("tennis", "padel"), "HAPPY EASTER", "Enjoy the break. See you back on court.",
         "HAPPY EASTER", "Enjoy the break. See you back on court.", "easter"),
        (f"halloween-{y}", D(y, 10, 31), D(y, 10, 31), ("tennis", "padel"), "HAPPY HALLOWEEN", "The scariest thing on tour: a deciding-set tiebreak.",
         "HALLOWEEN", "The scariest thing on tour: a deciding-set tiebreak.", "halloween"),
    ]
    return ev


def current(today, sport):
    for e in events(today.year):
        if sport in e[3] and e[1] <= today <= e[2]:
            return e
    return None


if __name__ == "__main__":
    for e in events(2027):
        print(e[0], e[1], "→", e[2], e[3])
