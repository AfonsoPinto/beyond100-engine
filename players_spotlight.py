"""Story semanal "Player spotlight" (destaque "Spotlight"), decisão do Afonso a 16/12/2026.
Domingo a partir das 12h (Lisboa), uma por conta: à vez entre os jogadores que nos autorizaram (autorizadas/lista.json),
com a foto que eles publicaram (autorizadas/registo.json). Sem foto ainda → pede-a (precisa.json) e tenta nas rondas seguintes.
Só o jogador é marcado. python players_spotlight.py [--force] [--sport tennis|padel]"""
import datetime as dt
import json
import os
import re
import sys
import time
from zoneinfo import ZoneInfo

import authorised as au

STATE = os.path.join(au.DIR, "spotlight.json")
DAY, HOUR = 6, 12
COUNTRY = {"ES": "SPAIN", "AR": "ARGENTINA", "PT": "PORTUGAL", "IT": "ITALY", "FR": "FRANCE", "BR": "BRAZIL", "BE": "BELGIUM",
           "NL": "NETHERLANDS", "SE": "SWEDEN", "MX": "MEXICO", "CL": "CHILE", "PY": "PARAGUAY", "US": "USA", "GB": "GREAT BRITAIN"}


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _sets(games, w):
    return " ".join(f"{a}-{b}" for a, b in zip(games[w - 1], games[2 - w]))


def tennis_stats(name):
    k = au._n(name)
    ms = {str(r.get("id")): r for r in _load("archive.json", []) + _load("results.json", [])}
    rec, last, rank, country, tour = [0, 0], None, None, None, None
    for r in sorted(ms.values(), key=lambda r: r.get("date") or ""):
        if r.get("winner") not in (1, 2):
            continue
        for i in (1, 2):
            p = r.get(f"p{i}") or {}
            if au._n(p.get("name")) != k:
                continue
            rank = p.get("rank") or p.get("ranking") or rank
            country = p.get("country") or country
            won = r["winner"] == i
            rec[0 if won else 1] += 1
            if won and r.get("games"):
                last = {"sets": _sets(r["games"], i), "tournament": (r.get("tournament") or "").split(",")[0].strip()}
            lg = (r.get("lg") or r.get("league") or r.get("tour") or "").upper()
            tour = "WTA" if "WTA" in lg or (r.get("gender") == "women") else ("ATP" if lg else tour)
    return {"record": tuple(rec) if sum(rec) else None, "last": last, "rank": rank, "country": (country or "").upper(), "tour": tour}


def padel_stats(name):
    from padel import fetch, posts
    k = au._n(name)
    pl = next((p for p in fetch.load("players.json", {}).values() if au._n(p.get("name")) == k), {})
    rec, last = [0, 0], None
    for m in sorted(fetch.load_matches().values(), key=lambda m: m.get("played_at") or ""):
        w = m.get("winner")
        if w not in ("team_1", "team_2"):
            continue
        for t in ("team_1", "team_2"):
            if any(au._n(p.get("name")) == k for p in posts.team(m, t)):
                won = t == w
                rec[0 if won else 1] += 1
                if won and m.get("score"):
                    n = lambda v: int(re.match(r"\d+", str(v)).group())
                    sets = " ".join(f"{n(s[w])}-{n(s[posts.other(w)])}" for s in m["score"])
                    tn = (fetch.load("tournaments.json", {}).get(str(m.get("tid"))) or {})
                    last = {"sets": sets, "tournament": posts.short_name(tn) if tn else ""}
    cc = (pl.get("nationality") or "").upper()
    return {"record": tuple(rec) if sum(rec) else None, "last": last, "rank": pl.get("ranking"),
            "country": COUNTRY.get(cc, cc), "tour": "PREMIER PADEL"}


def run(force=False, only=None):
    now = dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    if not force and not (now.weekday() == DAY and now.hour >= HOUR):
        print("Spotlight: não é domingo à tarde.")
        return
    wk = now.strftime("%G-W%V")
    st = _load(STATE, {})
    import stories
    import stories_design as sd
    for sport in ("tennis", "padel"):
        if only and sport != only:
            continue
        s = st.setdefault(sport, {"n": 0, "done": []})
        if s.get("week") == wk and not force:
            continue
        people = [e for e in _load(os.path.join(au.DIR, "lista.json"), []) if e.get("sport") == sport]
        if not people:
            continue
        people.sort(key=lambda e: (e["name"] in s["done"], e.get("date") or ""))       # quem ainda não saiu primeiro
        pick, ph = None, None
        for e in people:
            ph = au.photo(e["name"], sport, repeat_days=0)
            if ph:
                pick = e
                break
        if not pick:
            au.need_photo(f"spotlight-{sport}-{wk}", people[0]["name"], sport)
            print(f"Spotlight {sport}: sem fotos dos autorizados ainda; pedida a de {people[0]['name']}.")
            continue
        fp, cr, fn = ph
        stats = tennis_stats(pick["name"]) if sport == "tennis" else padel_stats(pick["name"])
        n = s["n"] + 1
        sd.use(sport)
        img, tags = sd.spotlight({"name": pick["name"], "n": n, "handle": pick["handle"], "photo": fp, "credit": cr, **stats})
        sid = f"player-{au.slug(pick['name'])}-{wk}"
        if sport == "tennis":
            os.makedirs("posts", exist_ok=True)
            name = f"story-{sid}.jpg"
            img.save(os.path.join("posts", name), quality=92)
            qf = "stories.json"
        else:
            from padel import posts as pp
            name = f"padel-story-{sid}.jpg"
            os.makedirs(pp.POSTS_DIR, exist_ok=True)
            img.save(os.path.join(pp.POSTS_DIR, name), quality=92)
            qf = os.path.join("padel", "data", "stories.json")
        q = _load(qf, [])
        if not any(x["id"] == sid for x in q):
            q.append({"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "tags": tags, **stories._layout_story(sport)})
            json.dump(q[-40:], open(qf, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        au.mark_used(fn)
        s.update(n=n, week=wk, done=(s["done"] + [pick["name"]])[-50:] if pick["name"] not in s["done"] else s["done"])
        if all(e["name"] in s["done"] for e in people):
            s["done"] = []                                                  # volta ao início da lista
        print(f"Spotlight {sport} №{n}: {pick['name']} na fila ({sid}).")
    os.makedirs(au.DIR, exist_ok=True)
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    a = sys.argv[1:]
    run("--force" in a, a[a.index("--sport") + 1] if "--sport" in a else None)
