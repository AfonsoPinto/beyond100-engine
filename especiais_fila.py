"""Posts especiais aprovados com data marcada (22/12/2026: Natal e Ano Novo sem depender do Claude nem do PC).
Lê especiais_fila.json (repositório de dados): [{id, account, due (UTC, ISO), expires, images: [urls], caption, tags: [por slide]}].
Publica cada um uma só vez, na primeira atualização depois de "due"; passado "expires" já não sai. Só entram posts com o OK do Afonso."""
import datetime as dt
import json
import sys

FILE = "especiais_fila.json"


def _t(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def due(items, now):
    return [x for x in items if not x.get("sent") and not x.get("error") and _t(x["due"]) <= now < _t(x["expires"])]


def _save(items):
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)


def main(now=None, publish=None):
    try:
        items = json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    now = now or dt.datetime.now(dt.timezone.utc)
    if publish is None:
        import ig_api
        publish = lambda x: ig_api.publish_carousel(x["account"], x["images"], x["caption"], item_tags=[json.dumps(t) if t else None for t in x.get("tags") or []])
    n = 0
    for x in due(items, now):
        try:
            x["ig_id"] = publish(x)
            x["sent"], x["sent_at"] = True, now.strftime("%Y-%m-%d %H:%M")
            n += 1
            print(f"Especial {x['id']}: publicado.")
        except Exception as e:                       # não insiste: pode ter saído apesar do erro (evita duplicados)
            x["error"] = f"{type(e).__name__}: {str(e)[:200]}"
            print(f"::warning::Especial {x['id']}: falhou ({x['error']})")
        _save(items)
    return n


if __name__ == "__main__":
    main()
    sys.exit(0)
