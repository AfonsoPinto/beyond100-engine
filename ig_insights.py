"""Estatísticas por publicação do @beyond100.tennis pela API oficial do Instagram (3/12/2026).

Para cada publicação dos últimos 60 dias: hora (Lisboa), tipo, visualizações, alcance e interações. Grava ig_insights.json
(repositório privado) e imprime um resumo por hora de publicação, para escolher as horas dos posts com dados reais.
Variáveis: IG_USER_ID, IG_ACCESS_TOKEN, GRAPH_HOST (por omissão graph.instagram.com), GRAPH_VERSION.
"""
import datetime as dt
import json
import os
import statistics
import sys

import requests

HOST = (os.environ.get("GRAPH_HOST") or "graph.instagram.com").strip()
VER = os.environ.get("GRAPH_VERSION", "v21.0")
OUT = "ig_insights.json"


def _get(url, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.get(url, params=params, timeout=30)
    if r.status_code >= 400:
        print("Instagram API:", r.status_code, (r.text or "")[:200].replace("\n", " "))
        return {}
    return r.json()


def main():
    if not os.environ.get("IG_ACCESS_TOKEN"):
        print("Sem IG_ACCESS_TOKEN: nada a fazer.")
        return 0
    base = f"https://{HOST}/{VER}"
    if not os.environ.get("IG_USER_ID"):                       # sem o segredo: descobre a conta pelo token
        if "facebook" in HOST:                                   # token de sistema (Facebook): página -> conta do Instagram
            pages = _get(f"{base}/me/accounts", fields="name,instagram_business_account{id,username}").get("data") or []
            ig = [(p.get("instagram_business_account") or {}) for p in pages]
            ig = [x for x in ig if x.get("id")]
            want = os.environ.get("IG_USERNAME", "")
            ig = [x for x in ig if not want or x.get("username") == want] or ig
            print("Contas que o token vê:", [x.get("username") for x in ig])
            os.environ["IG_USER_ID"] = ig[0]["id"] if ig else ""
        else:
            me = _get(f"{base}/me", fields="user_id,username")
            os.environ["IG_USER_ID"] = str(me.get("user_id") or me.get("id") or "")
            print("Conta:", me.get("username"))
        if not os.environ["IG_USER_ID"]:
            return 0
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)
    url, items = f"{base}/{os.environ['IG_USER_ID']}/media", []
    params = {"fields": "id,timestamp,media_type,media_product_type,permalink", "limit": 50}
    while url and len(items) < 300:
        d = _get(url, **params)
        params, stop = {}, False
        for m in d.get("data") or []:
            ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
            if ts < since:
                stop = True
                break
            items.append(m)
        url = None if stop else (d.get("paging") or {}).get("next")
    try:
        from zoneinfo import ZoneInfo
        lis = ZoneInfo("Europe/Lisbon")
    except Exception:
        lis = dt.timezone.utc
    rows = []
    for m in items:
        metrics = "views,reach,total_interactions,saved,shares"
        ins = _get(f"{base}/{m['id']}/insights", metric=metrics)
        val = {x["name"]: (x.get("values") or [{}])[0].get("value", x.get("total_value", {}).get("value")) for x in ins.get("data") or []}
        ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00")).astimezone(lis)
        rows.append({"id": m["id"], "when": ts.strftime("%Y-%m-%d %H:%M"), "hour": ts.hour, "weekday": ts.strftime("%a"),
                     "type": m.get("media_product_type") or m.get("media_type"), "permalink": m.get("permalink"), **val})
    json.dump({"updated": dt.datetime.now(dt.timezone.utc).isoformat()[:16], "posts": rows}, open(OUT, "w"), indent=1)
    print(f"Instagram: {len(rows)} publicações dos últimos 60 dias.")
    by = {}
    for r in rows:
        if isinstance(r.get("views"), (int, float)):
            by.setdefault(r["hour"], []).append(r["views"])
    for h in sorted(by):
        v = by[h]
        print(f"  {h:02d}h: {len(v):3d} posts · visualizações mediana {statistics.median(v):.0f} · média {statistics.mean(v):.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
