"""Escolha automática dos torneios a quem pedir vídeos (13/12/2026, Afonso: "quero tudo automático sem a minha interação").
Às segundas (ou com VR_FORCE=1): torneios de ténis da semana seguinte em categorias_torneios.json (Challenger 125/175 e WTA 125),
com conta de Instagram conhecida (handles_torneios.json) e ainda não contactados; confirma pela API do Instagram (business
discovery) que a conta existe e publica vídeos (VIDEO/REELS nas publicações recentes). Escreve até 3 em
autorizadas/torneios_contactar.json, para a tarefa do browser enviar o texto aprovado dos torneios. Padel: os torneios FIP
quase nunca têm conta própria (verificado a 13/12), por isso não entram."""
import datetime as dt
import json
import os
import re
import unicodedata

import ig_api

OUT = "autorizadas/torneios_contactar.json"
DONE = "autorizadas/torneios_contactados.json"
CATS = re.compile(r"challenger (75|1\d\d)|wta 125", re.I)


def _n(s):
    return re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split()


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def handle_for(t, handles):
    words = set(_n(t["city"]))
    for k, v in handles.items():
        if k.startswith("_") or not isinstance(v, str):
            continue
        kw = [w for w in _n(k) if w not in ("atp", "wta", "challenger", "itf")]
        if kw and all(w in words for w in kw):
            return v
    return None


def harvest(cal, handles):
    """Contas dos torneios a partir das legendas das contas oficiais (@atpchallenger, @wta): os @ com "open", "challenger",
    "tennis", "cup"… que partilham uma palavra rara com a cidade/nome de um torneio do calendário. Nunca altera entradas existentes."""
    acc = "tennis" if ig_api._tok("tennis") else None
    if not acc:
        return {}
    uid = ig_api.user_id(acc)
    tour_words = {}
    for t in cal:
        for w in _n(t.get("city")):
            if len(w) >= 5 and w not in ("tennis", "open", "challenger", "international", "championships", "trophy", "classic", "cup", "ladies"):
                tour_words.setdefault(w, set()).add(t["city"])
    new = {}
    for src in ("atpchallenger", "wta"):
        try:
            d = ig_api._req("GET", uid, acc, fields="business_discovery.username(%s){media.limit(80){caption}}" % src)
        except Exception as e:
            print(f"Contas dos torneios ({src}): falhou ({str(e)[:80]})")
            continue
        for m in ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []:
            for h in set(re.findall(r"@([A-Za-z0-9._]{3,30})", m.get("caption") or "")):
                if not re.search(r"open|challenger|tennis|tenis|cup|trophy|classic|championship|tournament", h, re.I):
                    continue
                hw = h.lower()
                cities = {c for w, cs in tour_words.items() if w in hw for c in cs}
                if len(cities) == 1:
                    key = "Challenger " + " ".join(w.capitalize() for w in _n(cities.pop()))
                    if key not in handles and not any(v.lower() == "@" + hw for v in handles.values() if isinstance(v, str)):
                        new[key] = "@" + h
    return new


def has_videos(handle):
    acc = "tennis" if ig_api._tok("tennis") else None
    if not acc:
        return None
    uid = ig_api.user_id(acc)
    d = ig_api._req("GET", uid, acc, fields="business_discovery.username(%s){media_count,media.limit(25){media_type,media_product_type}}" % handle.lstrip("@"))
    ms = ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []
    return sum(1 for m in ms if m.get("media_type") == "VIDEO" or m.get("media_product_type") == "REELS")


def main():
    today = dt.date.today()
    start, end = today + dt.timedelta(days=7 - today.weekday()), today + dt.timedelta(days=34 - today.weekday())   # 22/12/2026: 4 semanas de avanço
    cal = _load("categorias_torneios.json", []) + _load("calendario_challenger.json", [])
    handles = _load("handles_torneios.json", {})
    try:
        add = harvest(cal, handles)
    except Exception as e:
        add = {}
        print("Contas dos torneios: erro", type(e).__name__)
    if add:
        handles.update(add)
        json.dump(handles, open("handles_torneios.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"Contas dos torneios: {len(add)} novas pelas legendas oficiais ({', '.join(add.values())}).")
    if today.weekday() != 0 and os.environ.get("VR_FORCE") != "1":
        print("Pedidos de vídeos: só às segundas.")
        return ["handles_torneios.json"]
    done = {h.lower() for h in _load(DONE, [])}
    out, seen = [], set()
    for t in cal:
        try:
            d = dt.date.fromisoformat(t.get("start", ""))
        except ValueError:
            continue
        if not (start <= d <= end) or not CATS.search(t.get("label") or ""):
            continue
        h = handle_for(t, handles)
        if not h or h.lower() in done or h.lower() in seen:
            print(f"Pedidos de vídeos: {t['city']} ({t['label']}) sem conta conhecida ou já contactado.")
            continue
        try:
            nv = has_videos(h)
        except Exception as e:
            print(f"Pedidos de vídeos: {h}: a API não vê a conta ({str(e)[:80]}).")
            continue
        if not nv:
            print(f"Pedidos de vídeos: {h} não publica vídeos; fica de fora.")
            continue
        seen.add(h.lower())
        out.append({"tournament": t["city"].title(), "label": t["label"], "start": t["start"], "handle": h, "videos": nv,
                    "added": today.isoformat()})
        if len(out) >= 5:
            break
    os.makedirs("autorizadas", exist_ok=True)
    cur = [x for x in _load(OUT, []) if x.get("handle", "").lower() not in done]
    cur += [x for x in out if x["handle"].lower() not in {c.get("handle", "").lower() for c in cur}]
    json.dump(cur, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Pedidos de vídeos: {len(out)} torneios novos entre {start:%d/%m} e {end:%d/%m} ({', '.join(x['handle'] for x in out) or 'nenhum'}).")
    return [OUT, "handles_torneios.json"]


if __name__ == "__main__":
    main()
