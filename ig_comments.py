"""Comentários nas nossas publicações, pela API oficial da Meta (3/12/2026).

Lê os comentários das últimas 12 publicações de cada conta e grava ig_comments.json (repositório privado) com os que
ainda não têm resposta nossa. O painel mostra-os e a conversa diária dos comentários propõe respostas a partir daqui.
Nunca responde sozinho: responder é sempre com o OK do Afonso.
"""
import datetime as dt
import json
import sys

import ig_api

OUT = "ig_comments.json"


def pending(account):
    uid = ig_api.user_id(account)
    me = ig_api.USERNAMES[account]
    media = ig_api._req("GET", f"{uid}/media", account, fields="id,permalink,caption,timestamp,comments_count", limit=12).get("data") or []
    out = []
    for m in media:
        if not m.get("comments_count"):
            continue
        cs = ig_api._req("GET", f"{m['id']}/comments", account, fields="id,text,username,timestamp,replies{username}", limit=50).get("data") or []
        for c in cs:
            if c.get("username") == me:
                continue
            if any(r.get("username") == me for r in (c.get("replies") or {}).get("data") or []):
                continue
            out.append({"account": account, "comment_id": c["id"], "user": c.get("username"), "text": (c.get("text") or "")[:500],
                        "when": c.get("timestamp"), "post": m.get("permalink"), "post_caption": (m.get("caption") or "")[:120]})
    return out


def main():
    res = {"updated": dt.datetime.now(dt.timezone.utc).isoformat()[:16], "pending": []}
    for acc in ("tennis", "padel"):
        if not ig_api._tok(acc):
            continue
        try:
            res["pending"] += pending(acc)
        except ig_api.IGError as e:
            print(f"Comentários {acc}: falhou ({e})")
    res["pending"].sort(key=lambda c: c.get("when") or "", reverse=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Comentários por responder: {len(res['pending'])}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
