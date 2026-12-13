"""Fotos dos jogadores autorizados pela API oficial do Instagram (13/12/2026, Afonso: "nao depender de ti nem de subscrição").
Sem Claude e sem browser: para cada pedido em autorizadas/precisa.json ainda sem foto, lê as publicações recentes da conta
do jogador (business discovery; só funciona com contas profissionais — criador ou empresa) e escolhe uma imagem:
  - só imagens (ou a primeira imagem de um carrossel), dos últimos 180 dias, com pelo menos 1000 px de largura;
  - salta publicações já usadas (autorizadas/registo.json) e as que marcam várias pessoas na legenda (provável foto de grupo);
  - prefere publicações sem crédito a fotógrafo; se só houver com fotógrafo, usa-a e credita os dois ("Photo: @jogador / @fotógrafo").
A foto é descarregada e guardada por authorised_photo.process (mesmo formato e registo). Contas pessoais ou sem fotos
utilizáveis ficam para a tarefa do browser (o pedido continua em precisa.json)."""
import base64
import datetime as dt
import json
import os
import re

import authorised
import authorised_photo
import ig_api

PHOTOG = re.compile(r"(?:📷|📸|photo(?:s|graphy)?\s*(?:by|:|credit)|ph\s*:|foto(?:s|grafia)?\s*(?:de|:|by)|credit(?:s)?\s*:|pic\s*(?:by|:))\s*@?([A-Za-z0-9._]{2,30})?", re.I)
MENTION = re.compile(r"@([A-Za-z0-9._]{2,30})")


def _account(sport):
    for a in (sport, "tennis", "padel"):
        if ig_api._tok(a):
            return a
    return None


def candidates(handle, sport):
    acc = _account(sport)
    if not acc:
        raise RuntimeError("sem token da API do Instagram")
    uid = ig_api.user_id(acc)
    f = ("business_discovery.username(%s){media.limit(40){id,caption,media_type,media_url,permalink,timestamp,"
         "children{media_type,media_url}}}" % handle.lstrip("@"))
    d = ig_api._req("GET", uid, acc, fields=f)
    return ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []


def pick(media, handle, used_posts):
    now = dt.datetime.now(dt.timezone.utc)
    me = handle.lstrip("@").lower()
    best = []
    for m in media:
        try:
            ts = dt.datetime.strptime(m.get("timestamp", ""), "%Y-%m-%dT%H:%M:%S%z")
        except ValueError:
            continue
        if (now - ts).days > 180 or m.get("permalink") in used_posts:
            continue
        url = None
        if m.get("media_type") == "IMAGE":
            url = m.get("media_url")
        elif m.get("media_type") == "CAROUSEL_ALBUM":
            url = next((c.get("media_url") for c in (m.get("children") or {}).get("data") or [] if c.get("media_type") == "IMAGE"), None)
        if not url:
            continue
        cap = m.get("caption") or ""
        ph = PHOTOG.search(cap)
        photog = (ph.group(1) if ph and ph.group(1) else "")
        others = {x.lower() for x in MENTION.findall(cap)} - {me, photog.lower()}
        if len(others) > 3:                       # muitas pessoas marcadas: provável foto de grupo
            continue
        best.append((1 if ph else 0, -ts.timestamp(), url, m.get("permalink"), photog))
    best.sort()
    return best


def main():
    pend = authorised._load("precisa.json", {})
    if not pend:
        print("Autorizados (API): nada pedido.")
        return []
    reg = authorised._load("registo.json", [])
    used = {r.get("post") for r in reg}
    changed = []
    for key, x in list(pend.items()):
        if authorised.photo(x["player"], x.get("sport") or "tennis"):
            continue                              # já há foto utilizável; o motor trata do resto
        try:
            opts = pick(candidates(x["handle"], x.get("sport") or "tennis"), x["handle"], used)
        except Exception as e:                    # conta pessoal, privada ou erro da API: fica para o browser
            print(f"Autorizados (API): {x['player']} {x['handle']}: sem acesso ({str(e)[:120]}); fica para a tarefa do browser.")
            continue
        done = False
        for _, _, url, post, photog in opts[:3]:
            e = {"sport": x.get("sport") or "tennis", "player": x["player"], "handle": x["handle"], "post": post,
                 "url_b64": base64.b64encode(url.encode()).decode(), "photographer": ("@" + photog) if photog else ""}
            try:
                changed += authorised_photo.process(authorised_photo.A(e))
                used.add(post)
                done = True
                break
            except Exception as ex:
                print(f"Autorizados (API): {x['player']}: {post} falhou ({ex}); tenta a seguinte.")
        if not done:
            print(f"Autorizados (API): {x['player']}: nenhuma foto utilizável pela API; fica para a tarefa do browser.")
    return changed


if __name__ == "__main__":
    ch = main()
    prev = open(".inbox_changed").read().split() if os.path.exists(".inbox_changed") else []
    open(".inbox_changed", "w").write(" ".join(dict.fromkeys(prev + ch)))
