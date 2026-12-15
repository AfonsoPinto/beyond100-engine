"""Números de carreira e confrontos diretos no padel, juntando os dados correntes e o histórico desde 2018 (padel/history.py).

Só entram quadros principais e jogos com vencedor. Os títulos contam todos os níveis que guardamos (Premier Padel, FIP
Platinum a Bronze e World Padel Tour). (15/12/2026)
"""
from padel import fetch, history

_DB = None


def _db():
    global _DB
    if _DB is None:
        seen, by_p = {}, {}
        for m in list(history.load_matches()) + list(fetch.load_matches().values()):
            if m.get("winner") not in ("team_1", "team_2") or (m.get("draw") or "main") != "main":
                continue
            seen[str(m.get("id"))] = m
        for m in seen.values():
            for tm in ("team_1", "team_2"):
                for p in ((m.get("players") or {}).get(tm) or []):
                    if p.get("id") is not None:
                        by_p.setdefault(str(p["id"]), []).append((m, tm))
        _DB = by_p
    return _DB


def career(pid):
    """{'since', 'won', 'lost', 'titles', 'finals'} ou None se não houver jogos."""
    ms = _db().get(str(pid)) or []
    if not ms:
        return None
    won = sum(1 for m, tm in ms if m["winner"] == tm)
    fin = [(m, tm) for m, tm in ms if m.get("round") == 1]
    since = min((m.get("played_at") or "9999")[:4] for m, _ in ms)
    return {"since": since, "won": won, "lost": len(ms) - won, "finals": len(fin),
            "titles": sum(1 for m, tm in fin if m["winner"] == tm)}


def h2h(team_a, team_b, before=None):
    """Confrontos diretos entre dois pares (os mesmos dois jogadores de cada lado) antes de `before` (data ISO).
    Devolve {'a': vitórias do par A, 'b': vitórias do par B, 'since': ano do primeiro} ou None."""
    A = {str(p.get("id")) for p in team_a}
    B = {str(p.get("id")) for p in team_b}
    if len(A) != 2 or len(B) != 2:
        return None
    a = b = 0
    first = None
    for pid in A:
        for m, tm in _db().get(pid, []):
            if before and (m.get("played_at") or "") >= before:
                continue
            mine = {str(p.get("id")) for p in (m.get("players") or {}).get(tm) or []}
            opp = "team_2" if tm == "team_1" else "team_1"
            theirs = {str(p.get("id")) for p in (m.get("players") or {}).get(opp) or []}
            if mine != A or theirs != B:
                continue
            if m["winner"] == tm:
                a += 1
            else:
                b += 1
            y = (m.get("played_at") or "")[:4]
            first = min(first or y, y)
        break                                          # basta um jogador do par A: os jogos do par são os mesmos
    return {"a": a, "b": b, "since": first} if a + b else None
