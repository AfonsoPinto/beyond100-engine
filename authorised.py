"""Jogadores que nos autorizaram por mensagem (12/12/2026, Afonso).
- Ganham AUTH_BONUS pontos (por omissão 3) quando são os vencedores ("mais privilégio": podem repostar-nos).
- São SEMPRE marcados no post (a conta vem da lista, mesmo que falte no handles.json).
- Foto: a que publicaram no Instagram (photos/autorizadas/, descarregada por authorised_photo.py). Se ainda não houver,
  o post espera até AUTH_WAIT_H horas por ela (pedido em autorizadas/precisa.json, tratado pela tarefa do browser);
  depois segue com a foto licenciada, se houver.
- Vencedores que ainda não contactámos vão para autorizadas/contactar.json (a tarefa do browser envia a mensagem).

Ficheiros (repositório privado, pasta autorizadas/):
  lista.json        [{name, sport, handle, aliases?}]          escrito pelo Claude (quem disse sim)
  contactados.json  {"tennis": [@...], "padel": [@...]}       escrito pelo Claude (a quem já se mandou mensagem)
  registo.json      fotos guardadas                            escrito por authorised_photo.py
  precisa.json      {chave: {player, handle, sport, since, match?}}   escrito pelo motor (foto em falta)
  contactar.json    {@handle: {player, sport, rank, since, post}}     escrito pelo motor (a contactar)
  usadas.json       {ficheiro: timestamp}                      escrito pelo motor (rotação das fotos)"""
import json
import os
import re
import time
import unicodedata

DIR = "autorizadas"
AUTH_BONUS = float(os.environ.get("AUTH_BONUS") or "3")
AUTH_WAIT_H = float(os.environ.get("AUTH_WAIT_H") or "3")
CONTACT_MIN_RANK = {"tennis": 100, "padel": 20}          # só se contacta quem está fora do top 100 (ténis) / top 20 (padel)


def _n(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def slug(s):
    return _n(s).replace(" ", "-")


def _load(name, default):
    try:
        with open(os.path.join(DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(name, data):
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)


def entry(name, sport):
    """Registo do jogador na lista dos autorizados (ou None). Casa pelo nome ou pelos nomes alternativos, sem acentos."""
    k = _n(name)
    if not k:
        return None
    for e in _load("lista.json", []):
        if (e.get("sport") or "tennis") != sport:
            continue
        if k in {_n(e.get("name"))} | {_n(a) for a in e.get("aliases") or []}:
            return e
    return None


def handle(name, sport):
    """Conta a marcar: da lista dos autorizados ou, se não estiver lá, das contas encontradas pela tarefa do browser
    (autorizadas/handles_novos.json: {"tennis": {nome: @conta}, "padel": {...}}; fora de handles.json para não chocar com o motor)."""
    e = entry(name, sport)
    h = (e or {}).get("handle") or ""
    if not h:
        k = _n(name)
        h = next((v for n_, v in (_load("handles_novos.json", {}).get(sport) or {}).items() if _n(n_) == k), "") if k else ""
    return h if re.fullmatch(r"@[A-Za-z0-9._]{1,30}", h or "") else None


def collaborators(usernames, sport):
    """15/12/2026: das contas marcadas num post, as que nos autorizaram (jogadores em lista.json e torneios em
    torneios_autorizados.json) — vão como colaboradores do post."""
    ok = {(e.get("handle") or "").lstrip("@").lower() for e in _load("lista.json", []) if (e.get("sport") or "tennis") == sport}
    ok |= {(t.get("handle") or "").lstrip("@").lower() for t in _load("torneios_autorizados.json", []) if (t.get("sport") or "tennis") == sport}
    ok.discard("")
    out = []
    for u in usernames or []:
        u = (u.get("username") if isinstance(u, dict) else u or "").lstrip("@")
        if u and u.lower() in ok and u not in out:
            out.append(u)
    return out[:3]


def photo(name, sport, repeat_days=10):
    """(caminho, crédito) da foto autorizada usada há mais tempo; None se não houver nenhuma utilizável
    (nenhuma guardada, ou todas usadas há menos de repeat_days dias)."""
    e = entry(name, sport)
    if not e:
        return None
    base = "padel/photos/autorizadas" if sport == "padel" else "photos/autorizadas"
    names = {_n(e.get("name"))} | {_n(a) for a in e.get("aliases") or []}
    used = _load("usadas.json", {})
    opts = []
    for r in _load("registo.json", []):
        fp = os.path.join(base, r.get("file") or "")
        if (r.get("sport") or "tennis") == sport and _n(r.get("player")) in names and os.path.exists(fp):
            opts.append((used.get(r["file"], 0), fp, r.get("credit") or ("Photo: " + e["handle"]), r["file"]))
    if not opts:
        return None
    t, fp, cr, fn = min(opts)
    if time.time() - t < repeat_days * 86400:
        return None
    return fp, cr, fn


def mark_used(fn):
    u = _load("usadas.json", {})
    u[fn] = time.time()
    _save("usadas.json", u)


def need_photo(key, name, sport, match=None):
    """Pede a foto (para a tarefa do browser) e diz se o post ainda deve esperar por ela (True) ou seguir sem ela (False)."""
    e = entry(name, sport)
    if not e:
        return False
    p = _load("precisa.json", {})
    x = p.get(str(key)) or {"player": e["name"], "handle": e["handle"], "sport": sport, "since": time.time()}
    if match is not None:
        x["match"] = match
    p[str(key)] = x
    _save("precisa.json", p)
    wait = time.time() - x["since"] < AUTH_WAIT_H * 3600
    print(f"Autorizado {e['name']}: sem foto dele disponível (nenhuma guardada ou todas usadas há menos de 10 dias), " + ("o post espera por ela (pedido em autorizadas/precisa.json)." if wait else
          f"passou {AUTH_WAIT_H:g} h, segue com a foto licenciada."))
    return wait


def done_photo(key):
    p = _load("precisa.json", {})
    if p.pop(str(key), None) is not None:
        _save("precisa.json", p)


def pending_matches():
    """Jogos de ténis em espera de foto autorizada que já podem ser refeitos: foto chegou, ou passou o tempo de espera."""
    out = []
    for k, x in _load("precisa.json", {}).items():
        if (x.get("sport") or "tennis") != "tennis" or not x.get("match"):
            continue
        if photo(x["player"], "tennis") or time.time() - x.get("since", 0) >= AUTH_WAIT_H * 3600:
            out.append((k, x["match"]))
    return out


def maybe_contact(name, sport, hnd, rank=None, post=None):
    """Vencedor com post e conta conhecida, que não autorizou nem foi contactado: entra na lista a contactar."""
    if not hnd or entry(name, sport):
        return
    if isinstance(rank, int) and rank <= CONTACT_MIN_RANK.get(sport, 100):
        return
    h = "@" + hnd.lstrip("@").lower()
    done = {x.lower() for x in (_load("contactados.json", {}).get(sport) or [])}
    if h in done:
        return
    c = _load("contactar.json", {})
    if h in c:
        return
    c[h] = {"player": name, "sport": sport, "rank": rank, "post": post, "since": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    _save("contactar.json", c)
    print(f"{name} ({h}) entra na lista a contactar.")
