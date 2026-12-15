"""Beyond Padel: histórico da Padel API desde 2018 (FIP, Premier Padel e World Padel Tour), em padel/data/history/.

Decisão do Afonso (15/12/2026): usar o histórico novo da API (anúncio de 15/12: FIP Bronze, quadros completos dos
FIP Gold/Silver e do World Padel Tour 2018–2022). Fica à parte dos dados correntes: o site, os posts e as stories não
o leem como torneios ou jogos novos; só serve para números de carreira e confrontos diretos (padel/career.py).

Corre depois de padel.fetch, com teto próprio (PADEL_HIST_REQ, 30 por execução), o mesmo intervalo de 10 pedidos/min
e a mesma pausa pedida pela API (cooldown.json). Os registos públicos só mostram contagens.
"""
import collections
import json
import os
import time

from padel import fetch

HDIR = "history"
YEARS = range(2018, int(time.strftime("%Y")) + 1)
HIST_REQ = int(os.environ.get("PADEL_HIST_REQ") or "30")
# a API publica o histórico em duas fases (até 24/12 e até 31/12/2026): o que foi lido antes volta a ser lido uma vez
REFRESH_AFTER = os.environ.get("PADEL_HIST_REFRESH") or "2027-01-01"
SKIP_LEVELS = {"fip_promotion", "fip_rise", "fip_star", "fip_other", "junior", "senior", "promises"}
KEEP = ("id", "category", "round", "round_name", "played_at", "winner", "score", "status", "draw", "index")


class HistApi(fetch.Api):
    def __init__(self):
        super().__init__()
        # 15/12/2026: corre logo a seguir ao padel.fetch; sem esta folga o 1.º pedido passava o limite de 10/min (429 e pausa)
        self.last = time.time() + 60 - fetch.GAP_S

    def get(self, path, **params):
        if self.n >= HIST_REQ:
            raise fetch.Budget("teto do histórico nesta execução")
        old = fetch.MAX_REQ
        fetch.MAX_REQ = 10 ** 6                        # o teto que conta é o do histórico
        try:
            return super().get(path, **params)
        finally:
            fetch.MAX_REQ = old


def _slim(m, tid):
    o = {k: m.get(k) for k in KEEP if m.get(k) is not None}
    o["tid"] = tid
    o["players"] = {tm: [{k: p.get(k) for k in ("id", "name", "short_name", "nationality") if p.get(k) is not None}
                         for p in ((m.get("players") or {}).get(tm) or [])] for tm in ("team_1", "team_2")}
    return o


def load_tours():
    return fetch.load(os.path.join(HDIR, "tournaments.json"), {})


def load_matches():
    """Jogos do histórico (só os acabados), um ficheiro por torneio."""
    out = []
    d = os.path.join(fetch.DATA, HDIR, "matches")
    if os.path.isdir(d):
        for fn in os.listdir(d):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(d, fn), encoding="utf-8") as f:
                        out += json.load(f)
                except (OSError, ValueError):
                    pass
    return out


def today():
    return time.strftime("%Y-%m-%d", time.gmtime())


def run():
    api = HistApi()
    st = fetch.load(os.path.join(HDIR, "state.json"), {})
    tours = load_tours()
    current = fetch.load("tournaments.json", {})
    cut = fetch.day(-190)                                 # o que é mais recente já está nos dados correntes
    try:
        # 1) lista de torneios de cada ano (sem filtro de nível, para apanhar os do World Padel Tour), uma vez por ano
        #    e de novo depois de REFRESH_AFTER
        lists = st.setdefault("lists", {})
        for y in YEARS:
            done = lists.get(str(y))
            if done and not (done < REFRESH_AFTER <= today()):
                continue
            rows = api.all_pages("/tournaments", max_pages=12, after_date=f"{y}-01-01", before_date=f"{y}-12-31")
            print(f"Padel histórico {y}: {len(rows)} torneios, níveis {dict(collections.Counter(t.get('level') or '?' for t in rows))}")
            for t in rows:
                tid = str(t.get("id"))
                if (t.get("level") or "") in SKIP_LEVELS or (t.get("start_date") or "") >= cut or tid in current:
                    continue
                old = tours.get(tid) or {}
                tours[tid] = {k: t.get(k) for k in ("id", "name", "level", "location", "country", "start_date", "end_date", "status")}
                tours[tid]["_synced"] = old.get("_synced", "")
            lists[str(y)] = today()
            fetch.save(os.path.join(HDIR, "tournaments.json"), tours)
        # 2) jogos de cada torneio acabado, dos mais recentes para os mais antigos
        due = [t for t in tours.values() if (t.get("status") or "finished") == "finished"
               and (not t.get("_synced") or t["_synced"] < REFRESH_AFTER <= today())]
        due.sort(key=lambda t: t.get("end_date") or "", reverse=True)
        for t in due:
            tid = str(t["id"])
            n0 = len(api.log)
            rows = api.all_pages(f"/tournaments/{tid}/matches", max_pages=10)
            if any(x[1] != 200 for x in api.log[n0:]) or not rows:
                print(f"Padel histórico: torneio {tid} sem jogos ({[x[1] for x in api.log[n0:]]}); fica para depois")
                t["_synced"] = t.get("_synced") or ""
                t["_empty"] = t.get("_empty", 0) + 1
                if t["_empty"] < 3:
                    continue
            ms = [_slim(m, tid) for m in rows if m.get("winner") in ("team_1", "team_2")]
            fetch.save(os.path.join(HDIR, "matches", f"{tid}.json"), ms)
            t["_synced"] = today()
            fetch.save(os.path.join(HDIR, "tournaments.json"), tours)
    except fetch.Budget as e:
        print("Padel histórico:", e)
    st["last_requests"] = api.n
    print("Padel histórico: respostas", dict(collections.Counter(x[1] for x in api.log)))
    left = sum(1 for t in tours.values() if not t.get("_synced") or t["_synced"] < REFRESH_AFTER <= today())
    st["left"] = left
    fetch.save(os.path.join(HDIR, "state.json"), st)
    lv = collections.Counter(t.get("level") or "?" for t in tours.values())
    print(f"Padel histórico: {api.n} pedidos · {len(tours)} torneios ({left} por ler) · níveis {dict(lv)}")


if __name__ == "__main__":
    run()
