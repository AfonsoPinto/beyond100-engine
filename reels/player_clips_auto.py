"""Vídeos novos dos jogadores que autorizaram (22/12/2026, Afonso): procura-os sozinho, faz o Reel e deixa-o à espera do OK no admin.

Uma vez por dia (API oficial do Instagram, sem Claude, sem browser, sem PC). Um vídeo só entra se:
  - o jogador está em autorizadas/lista.json e publicou o vídeo há menos de CLIP_MAX_AGE_D dias (7);
  - é vertical, dura 6 a 60 s e não é publicidade (nem parceria, sorteio, etc.);
  - tem contexto: o jogador teve jogo nos últimos 21 dias (o torneio vai no Reel), ou a modalidade está em pausa de época;
  - o jogador não saiu num Reel nos últimos 10 dias (não repetir sempre os mesmos).
No máximo um à espera por modalidade. Fica "pending": só sai depois de o Afonso o aprovar em Admin > Publicações > Reels.
O atleta vai sempre marcado e creditado. Sem OK em 10 dias, caduca."""
import datetime as dt
import json
import os
import re
import subprocess

from reels import make as rm

SEEN = "autorizadas/jogadores_videos.json"
AGE_D = float(os.environ.get("CLIP_MAX_AGE_D") or "7")
REPEAT_D = 10      # o mesmo atleta só volta a um Reel passado este prazo (24/12/2026, Afonso: 21 -> 10)
CONTEXT_D = 21     # o último jogo conta como contexto até este prazo
AD = re.compile(r"#ad\b|\bads?\b|#pub(li)?\b|\bpub\b|publicidad|sponsor|paid partnership|parceria|colaboraci[oó]n pagad|werbung|anzeige|giveaway|sorteo|sorteio|"
                r"discount|descuento|desconto|\bcode\b|c[oó]digo|promo|shop|tienda|loja|link in bio|搭配|消費", re.I)
C = {"por": "Portugal", "pt": "Portugal", "esp": "Spain", "es": "Spain", "pol": "Poland", "ger": "Germany", "ned": "Netherlands", "fra": "France", "fr": "France",
     "ita": "Italy", "it": "Italy", "arg": "Argentina", "ar": "Argentina", "tpe": "Chinese Taipei", "usa": "United States", "us": "United States", "gbr": "Great Britain", "bra": "Brazil", "br": "Brazil"}


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _when(m):
    return dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")


def off_season(sport, day):
    """Pausa: ténis 1/12–3/1; padel (Premier) 10/12–14/2."""
    md = (day.month, day.day)
    return md >= (12, 1) or md <= (1, 3) if sport == "tennis" else md >= (12, 10) or md <= (2, 14)


def facts(p, today):
    """(ranking, país, último torneio, género) a partir dos nossos dados."""
    names = {n.lower() for n in [p["name"]] + (p.get("aliases") or [])}
    lim = (today - dt.timedelta(days=CONTEXT_D)).isoformat()
    rank = country = last = gender = None
    if p["sport"] == "tennis":
        for v in _load("ranks.json", {}).values():
            if (v.get("name") or "").lower() in names:
                rank, country = v.get("rank"), C.get((v.get("country") or "").lower())
        for r in sorted(_load("results.json", []), key=lambda r: r.get("date") or ""):
            if {r["p1"]["name"].lower(), r["p2"]["name"].lower()} & names:
                gender = r.get("gender") or gender
                if (r.get("date") or "") >= lim:
                    last = (r.get("tournament") or "").split(",")[0]
    else:
        pid = None
        for g, v in _load("padel/data/rankings.json", {}).items():
            for r in (v.get("rows") if isinstance(v, dict) else None) or []:
                if (r.get("name") or "").lower() in names:
                    pid, rank, country, gender = r.get("id"), r.get("ranking"), C.get((r.get("nationality") or "").lower()), r.get("category") or g
        if pid:
            from padel.fetch import load_matches
            tours = _load("padel/data/tournaments.json", {})
            for m in sorted(load_matches().values(), key=lambda m: str(m.get("date") or m.get("played_at") or "")):
                if str(m.get("date") or m.get("played_at") or "")[:10] >= lim and re.search(r'"id": %s\b' % pid, json.dumps(m.get("players") or m.get("teams") or {})):
                    t = tours.get(str(m.get("tid"))) if isinstance(tours, dict) else None
                    last = (t or {}).get("name") or last
    last = re.sub(r"\s*\(.*?\)|\s+20\d\d\b", "", last).strip() if last else None
    return rank, country, last, gender


def good(m, now):
    cap = m.get("caption") or ""
    return bool(m.get("media_url")) and 0 <= (now - _when(m)).total_seconds() <= AGE_D * 86400 and not AD.search(cap)


def recent_athletes(st, now):
    out = set()
    for i in st["items"]:
        if i.get("skipped"):
            continue
        try:
            t = dt.datetime.strptime(i.get("posted") or i["due"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        except (KeyError, ValueError):
            continue
        if abs((now - t).days) < REPEAT_D:
            out |= {str(u).lower().lstrip("@") for u in i.get("tags") or []}
    return out


def short(p):
    """Nome curto: a alcunha mais curta com nome e apelido (ex.: Patricia Maria Ribeiro -> Patricia Ribeiro)."""
    return min([p["name"]] + [a for a in p.get("aliases") or [] if len(a.split()) >= 2], key=lambda a: (len(a), not a.isascii()))


def caption(p, rank, ctx):
    n, h = short(p), p["handle"]                                      # só factos nossos: não diz o que se vê no vídeo
    bits = ([f"No. {rank} in the world"] if rank else []) + [f"latest tournament: {ctx}" if ctx else "getting ready for the new season"]
    first = f"Straight from {n}'s own feed ({h}). " + (", ".join(bits))[:1].upper() + (", ".join(bits))[1:] + "."
    ten = p["sport"] == "tennis"
    tag = re.sub(r"[^A-Za-z]", "", n.split()[-1])
    return "\n".join([first, "", f"🎥 Video: {h}", "Follow @beyond100.tennis for the stories beyond the top 100." if ten else "Follow @beyond100.padel for padel beyond the big names.",
                      "", f"#tennis #{tag} #Beyond100" if ten else f"#padel #{tag} #BeyondPadel"])


def main(now=None, fetch=None, dl=None):
    now = now or rm.now()
    seen = _load(SEEN, {"checked": "", "used": []})
    today = now.astimezone(rm.LIS).date()
    if seen.get("checked") == today.isoformat() or now.astimezone(rm.LIS).hour < 9:
        return
    from reels import player_clip, tournament_video as tv
    fetch = fetch or tv.videos
    st = rm.load()
    old = 0
    for i in st["items"]:                                             # 10 dias sem OK: caduca e liberta o lugar
        if i.get("kind") == "player_clip" and i.get("approval") == "pending" and not i.get("posted") and not i.get("skipped"):
            if (now - dt.datetime.strptime(i["due"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)).days >= 10:
                i["skipped"] = "sem aprovação"; old += 1
    recent = recent_athletes(st, now)
    waiting = {i["sport"] for i in st["items"] if i.get("kind") == "player_clip" and i.get("approval") == "pending" and not i.get("posted") and not i.get("skipped")}
    cands = []
    for p in _load("autorizadas/lista.json", []):
        if p["sport"] in waiting or p["handle"].lower().lstrip("@") in recent:
            continue
        try:
            vs = [m for m in fetch(p["handle"], p["sport"]) if good(m, now) and m.get("permalink") not in seen["used"]]
        except Exception as e:
            print(f"Vídeos de jogadores: {type(e).__name__}"); continue
        cands += [(_when(m), p, m) for m in vs]
    cands.sort(key=lambda x: x[0], reverse=True)
    done = set()
    for _, p, m in cands:
        if p["sport"] in done:
            continue
        rank, country, last, gender = facts(p, today)
        if not last and not off_season(p["sport"], today):
            continue
        os.makedirs("_reel", exist_ok=True)
        src, i = "_reel/pc_src.mp4", f"clip-{re.sub(r'[^a-z0-9]+', '-', p['handle'].lower()).strip('-')}-{m['timestamp'][:10]}"
        try:
            if dl:
                dl(m, src)
            else:
                import requests
                r = requests.get(m["media_url"], timeout=300); r.raise_for_status(); open(src, "wb").write(r.content)
            T = tv.dur(src)
            w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", src],
                                           capture_output=True, text=True).stdout.strip().split("x")[:2])
            if not 6 <= T <= 60 or w / h > 0.62:
                seen["used"].append(m["permalink"]); continue
            os.makedirs(rm.DIR, exist_ok=True)
            out = os.path.join(rm.DIR, i + ".mp4")
            sub = " · ".join(x for x in (country, f"No. {rank} in the world" if rank else None) if x) or "Off-season work"
            player_clip.render(src, out, p["sport"], short(p), p["handle"], (last or "Off-season").upper(), sub, end=2.4)
            if os.path.getsize(out) > 24.5e6:                          # limite de 25 MB por ficheiro no site
                os.remove(out); seen["used"].append(m["permalink"]); print("Vídeos de jogadores: ficheiro grande demais, fica de fora."); continue
        except Exception as e:
            print(f"Vídeos de jogadores: falhou ({type(e).__name__}: {str(e)[:100]})"); continue
        due = rm.at_lisbon(today + dt.timedelta(days=1), 13, 0)
        st["items"].append(dict(id=i, kind="player_clip", sport=p["sport"], gender=gender or "", tournament=last or "Off-season", champ=short(p), file=i + ".mp4",
                                due=rm.iso(due), made=rm.iso(now), caption=caption(p, rank, last), posted=None, v=rm.VERSION, approval="pending",
                                tags=[p["handle"].lstrip("@")], source=m["permalink"]))
        st["done"].append(i); seen["used"].append(m["permalink"]); done.add(p["sport"])
        print(f"Vídeos de jogadores: 1 Reel de {p['sport']} à espera de aprovação no admin.")
    seen["checked"] = today.isoformat(); seen["used"] = seen["used"][-300:]
    if done or old:
        json.dump(st, open(rm.STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs("autorizadas", exist_ok=True)
    json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
