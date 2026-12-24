"""Stories de padel (3/12/2026), com o mesmo desenho das de ténis (stories_design, cores do padel):
  campeões (dia de finais, 1 por categoria), resultados do dia (a partir de STORY_HOUR UTC, 3+ jogos) e jogos a seguir
  hoje (de manhã, caduca à hora do 1.º jogo). Fila: padel/data/stories.json; o envio é o mesmo do ténis
  (publisher._send_stories: máx. 3 por dia, 3 h de intervalo), pela conta @beyond100.padel.

  python -m padel.stories make        -> gera o que faltar
  python -m padel.stories send        -> envia (se PADEL_PUBLISH=1)
Fotos: as mesmas dos posts (fotos livres e, sem elas, Red Bull Content Pool com o crédito). Marcações só de perfis
confirmados em padel/data/handles.json."""
import datetime as dt
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import foto_cards  # noqa: E402
import stories  # noqa: E402
from padel import posts  # noqa: E402
from padel.fetch import load, load_matches, DATA  # noqa: E402

QUEUE = os.path.join(DATA, "stories.json")
HANDLES = os.path.join(DATA, "handles.json")
STORY_HOUR = int(os.environ.get("STORY_HOUR") or "20")
OOP_HOUR = int(os.environ.get("ORDER_STORY_HOUR") or "9")
RSHORT = {1: "Final", 2: "SF", 4: "QF", 8: "R16", 16: "R32"}


def _q():
    try:
        with open(QUEUE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(q):
    with open(QUEUE, "w", encoding="utf-8") as f:
        json.dump(q[-40:], f, ensure_ascii=False, indent=2)


def _handle(p):
    try:
        with open(HANDLES, encoding="utf-8") as f:
            h = json.load(f).get(p.get("name") or "")
    except (OSError, ValueError):
        return None
    return h if isinstance(h, str) and re.fullmatch(r"@[A-Za-z0-9._]{1,30}", h) else None


def _pair(ps):
    return " / ".join(p.get("short_name") or (p.get("name") or "").split()[-1] for p in ps)


def _best(ps, rk):
    r = [rk.get(str(p.get("id"))) for p in ps if rk.get(str(p.get("id")))]
    return min(r) if r else None


def _side(ps, rk, tname):
    ph = posts.best_photo(ps, tname) or {}
    hs = [h for h in (_handle(p) for p in ps) if h]
    return {"name": _pair(ps), "rank": _best(ps, rk), "photo": ph.get("path"), "credit": (ph.get("credit") or "").replace("Photo: ", ""),
            "handle": "  ".join(hs) or None, "handles": hs, "rbcp": ph.get("rbcp")}


def _label(m, t, short=False):
    tn = re.sub(r"\s+20\d\d$", "", posts.short_name(t))
    rd = RSHORT.get(m.get("round")) if short else posts.ROUND.get(m.get("round"), m.get("round_name") or "")
    return " · ".join(x for x in ([tn, rd] if short else [posts.level_tag(t), tn, rd]) if x)


def _sets(m):
    w = m["winner"]
    o = posts.other(w)
    n = lambda v: int(re.match(r"\d+", str(v)).group())        # 16/12/2026: "6(3)" (tie-break) partia as stories
    return [(n(s[w]), n(s[o])) for s in m["score"]]


def _utc(m):
    try:
        return dt.datetime.fromisoformat(m["scheduled_at"]).astimezone(dt.timezone.utc)
    except (KeyError, TypeError, ValueError):
        return None


def _tags(sides, positions):
    """Todos os perfis confirmados do par (no máx. 2 por par), na posição da foto."""
    out = []
    for s, (x, y) in zip(sides, positions):
        for k, h in enumerate(s.get("handles") or []):
            out.append({"username": h.lstrip("@"), "x": round(x + 0.04 * k, 3), "y": round(y, 3)})
    return out


def _add(q, sid, img_tags, extra, sides):
    img, _ = img_tags
    name = f"padel-story-{sid}.jpg"
    os.makedirs(posts.POSTS_DIR, exist_ok=True)
    img.save(os.path.join(posts.POSTS_DIR, name), quality=92)
    site = os.path.join(posts.ROOT, "site", "posts")
    if os.path.isdir(os.path.join(posts.ROOT, "site")):
        os.makedirs(site, exist_ok=True)
        shutil.copy(os.path.join(posts.POSTS_DIR, name), site)
    rb = [s["rbcp"] for s in sides if s.get("rbcp")]
    q.append({"id": sid, "image": name, "sent": False, "created": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), **extra, **stories._layout_story("padel"),
              **({"rbcp": rb} if rb else {})})
    print(f"Padel story {sid}: na fila.")


def make(force=False):
    import stories_design as sd
    sd.use("padel")
    q = _q()
    have = {e["id"] for e in q}
    now = dt.datetime.now(dt.timezone.utc)
    day = now.date().isoformat()
    tours = load("tournaments.json", {})
    rk = posts.ranks()
    from padel.fetch import content_matches
    ms = [m for m in content_matches(load_matches().values(), tours) if (m.get("draw") or "main") == "main"]
    lab = lambda d: dt.date.fromisoformat(d).strftime("%b %d").replace(" 0", " ").upper()
    # jogos a seguir hoje (manhã)
    sid = f"watch-{day}"
    if sid not in have and (force or OOP_HOUR <= now.hour < OOP_HOUR + 4):
        up = [m for m in ms if m.get("status") not in ("finished", "retired") and _utc(m) and _utc(m) > now and _utc(m).date() == now.date()
              and len(posts.team(m, "team_1")) == 2 and len(posts.team(m, "team_2")) == 2]
        up.sort(key=lambda m: (posts.rank_sum(posts.team(m, "team_1"), rk) + posts.rank_sum(posts.team(m, "team_2"), rk)))
        rows, sides, pick = [], [], []
        for m in up:                                     # 14/12/2026 (Afonso): nada sai sem foto do jogador (os dois lados)
            t = tours.get(str(m.get("tid"))) or {}
            a, b = _side(posts.team(m, "team_1"), rk, t.get("name")), _side(posts.team(m, "team_2"), rk, t.get("name"))
            if a.get("photo") and b.get("photo"):
                pick.append((m, a, b))
            if len(pick) == 3:
                break
        pick.sort(key=lambda z: _utc(z[0]))
        for m, a, b in pick:
            t = tours.get(str(m.get("tid"))) or {}
            rows.append({"time": _utc(m).strftime("%H:%M"), "label": _label(m, t, short=True), "a": a, "b": b})
            sides += [a, b]
        pick = [z[0] for z in pick]
        if len(pick) >= 3:
            img = sd.watch(lab(day), rows)
            pos = [(0.2 if i % 2 == 0 else 0.8, (640 + 26 + 84 + 320 * (i // 2)) / 1920) for i in range(len(sides))]
            pos = foto_cards.pos_watch("padel", len(rows)) or pos
            _add(q, sid, img, {"tags": _tags(sides, pos), "expires": pick[0] and _utc(pick[0]).strftime("%Y-%m-%d %H:%M")}, sides)
        elif up or force:
            print(f"Padel story da manhã: só {len(pick)} jogos, não sai.")
    # campeões e resultados (à noite)
    if force or now.hour >= STORY_HOUR:
        done = [m for m in ms if (m.get("played_at") or "") == day and m.get("status") in ("finished", "retired") and m.get("winner")]
        for m in [m for m in done if m.get("round") == 1][:2]:
            sid = f"champion-{m.get('id')}"
            if sid in have:
                continue
            t = tours.get(str(m.get("tid"))) or {}
            W, L = posts.team(m, m["winner"]), posts.team(m, posts.other(m["winner"]))
            c = _side(W, rk, t.get("name"))
            if not c.get("photo"):                        # 14/12/2026 (Afonso): nada sai sem foto do jogador
                print(f"Padel story de campeão {m.get('id')}: sem foto, não sai.")
                continue
            c.update(opp=_pair(L), opp_rank=_best(L, rk), sets=_sets(m), level=posts.level_tag(t), tournament=posts.short_name(t), date=lab(day))
            img = sd.champion(c)
            _add(q, sid, img, {"tags": _tags([c], [foto_cards.pos_vencedor("padel")])}, [c])       # 16/12/2026 (Afonso): só quem ganha
        # 16/12/2026 (Afonso: destaque "Upsets" também no padel): a maior surpresa do dia, no máx. 1 por dia, como no ténis
        if not any(e["id"].startswith("upset-") and e.get("created", "")[:10] == day for e in q):
            ups, _all = [], load_matches()
            _all = list(_all.values()) if isinstance(_all, dict) else _all
            for m in done:
                if m.get("round") == 1:
                    continue
                t = tours.get(str(m.get("tid"))) or {}
                try:
                    info = posts.interest(m, t, rk, _all, tours)
                except Exception:
                    continue
                if info and info.get("surprise"):
                    ups.append((info.get("gap") or 0, m, t))
            ups.sort(key=lambda z: -z[0])
            for _, m, t in ups[:3]:
                sid = f"upset-{m.get('id')}"
                if sid in have:
                    continue
                W, L = posts.team(m, m["winner"]), posts.team(m, posts.other(m["winner"]))
                c = _side(W, rk, t.get("name"))
                if not c.get("photo"):                    # nada sai sem foto do jogador
                    continue
                c.update(opp=_pair(L), opp_rank=_best(L, rk), sets=_sets(m), level=posts.level_tag(t), tournament=posts.short_name(t),
                         date=lab(day), title="UPSET")
                img = sd.champion(c)
                _add(q, sid, img, {"tags": _tags([c], [foto_cards.pos_vencedor("padel")])}, [c])
                break
        sid = f"results-{day}"
        if sid not in have and len(done) >= 3:
            done.sort(key=lambda m: (-(m.get("round") == 1), m.get("round") or 99, posts.rank_sum(posts.team(m, m["winner"]), rk)))
            rows = []
            for m in done:
                if len(rows) >= 4:
                    break
                t = tours.get(str(m.get("tid"))) or {}
                W, L = posts.team(m, m["winner"]), posts.team(m, posts.other(m["winner"]))
                x = _side(W, rk, t.get("name"))
                x.update(opp=_pair(L), opp_rank=_best(L, rk), sets=_sets(m), label=_label(m, t))
                x["opp_h"] = [h for h in (_handle(p) for p in L) if h]
                if x.get("photo"):                               # 14/12/2026 (Afonso): nada sai sem foto do jogador
                    rows.append(x)
            if len(rows) < 2:
                print("Padel story de resultados: menos de 2 vencedores com foto, não sai.")
                rows = None
        if sid not in have and len(done) >= 3 and rows:
            img = sd.results(lab(day), rows)
            pos = [(0.5, 0.26)] + [(0.12, (1130 + 70 + 160 * i) / 1920) for i in range(len(rows) - 1)]
            _add(q, sid, img, {"tags": _tags(rows, pos)}, rows)                 # 16/12/2026 (Afonso): só os vencedores
    _save(q)


if __name__ == "__main__":
    if "send" in sys.argv:
        if (os.environ.get("PADEL_PUBLISH") or "0") != "1":
            print("Padel stories: PADEL_PUBLISH não está a 1, nada enviado.")
        else:
            import publisher
            publisher._send_stories("padel", QUEUE)
    else:
        make("--force" in sys.argv)
