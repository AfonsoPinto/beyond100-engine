"""Validação dos perfis de Instagram dos jogadores pela API oficial (13/12/2026; substitui a validação pelo browser).
Para cada @ em handles.json, padel/data/handles.json, autorizadas/handles_novos.json e autorizadas/lista.json, lê o perfil por
business discovery (nome, bio, seguidores, publicações) e classifica:
  ok       nome do perfil bate com o jogador (apelido presente) e o perfil é de ténis/padel ou tem dimensão de atleta;
  duvida   o perfil existe mas o nome não bate (pode ser homónimo ou conta antiga);
  sem_api  a API não vê a conta (conta pessoal, privada ou o @ já não existe) — fica para a tarefa do browser.
Nunca apaga nada: escreve handles_validacao.json (repositório privado) para decidir. No máximo VAL_MAX perfis por execução
(os validados há mais tempo primeiro), para não gastar o limite da API."""
import json
import os
import re
import time
import unicodedata

import ig_api

OUT = "handles_validacao.json"
MAX = int(os.environ.get("VAL_MAX") or "60")
SPORT = re.compile(r"tenn?is|padel|pádel|atp|wta|itf|challenger|premier|fip|racket|raqueta|player|jugador|jogador|athlete|atleta|pro\b", re.I)


def _n(s):
    return re.sub(r"[^a-z ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split()


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def handles():
    out = {}
    for fp, sport in (("handles.json", "tennis"), ("padel/data/handles.json", "padel")):
        for k, v in _load(fp, {}).items():
            if not k.startswith("_") and isinstance(v, str) and v.startswith("@"):
                out[(v.lower(), sport)] = k
    for sport, d in (_load("autorizadas/handles_novos.json", {}) or {}).items():
        for k, v in (d or {}).items():
            out[(v.lower(), sport)] = k
    for e in _load("autorizadas/lista.json", []):
        if e.get("handle"):
            out[(e["handle"].lower(), e.get("sport") or "tennis")] = e.get("name")
    return out


def check(account, uid, handle, name):
    f = "business_discovery.username(%s){username,name,biography,followers_count,media_count}" % handle.lstrip("@")
    try:
        d = ig_api._req("GET", uid, account, fields=f).get("business_discovery") or {}
    except Exception as e:
        return {"result": "sem_api", "why": str(e)[:120]}
    pn, nm = set(_n(d.get("name")) + _n((d.get("username") or "").replace(".", " ").replace("_", " "))), _n(name)
    last = [w for w in nm if len(w) >= 4] or nm
    hit = any(w in pn or any(w in x for x in pn) for w in last)
    sporty = bool(SPORT.search(d.get("biography") or "")) or (d.get("followers_count") or 0) >= 3000
    res = "ok" if hit and sporty else "duvida"
    return {"result": res, "profile_name": d.get("name"), "followers": d.get("followers_count"), "posts": d.get("media_count"),
            "bio": (d.get("biography") or "")[:160], "why": "" if res == "ok" else ("nome não bate" if not hit else "perfil sem sinais de ténis/padel")}


def main():
    acc = "tennis" if ig_api._tok("tennis") else ("padel" if ig_api._tok("padel") else None)
    if not acc:
        print("Validação: sem token da API.")
        return
    uid = ig_api.user_id(acc)
    res = _load(OUT, {})
    todo = sorted(handles().items(), key=lambda kv: (res.get(kv[0][0]) or {}).get("checked", ""))
    n = 0
    for (h, sport), name in todo[:MAX]:
        r = check(acc, uid, h, name)
        r.update({"player": name, "sport": sport, "checked": time.strftime("%Y-%m-%d")})
        res[h] = r
        n += 1
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    c = {}
    for r in res.values():
        c[r["result"]] = c.get(r["result"], 0) + 1
    print(f"Validação: {n} perfis verificados agora; total {c}.")
    for h, r in sorted(res.items()):
        if r["result"] == "duvida":
            print(f"  dúvida: {r['player']} -> {h} ({r.get('profile_name')}; {r.get('why')})")


if __name__ == "__main__":
    main()
