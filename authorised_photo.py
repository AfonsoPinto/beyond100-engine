"""Foto de um jogador que nos autorizou por mensagem (12/12/2026, Afonso: "Quero a coisa automática").
Uso (workflow authorised_photo.yml, de 15 em 15 minutos):
  python authorised_photo.py --queue
  Lê os pedidos de autorizadas/pedidos.json (repositório privado), escritos pelo Claude depois de ler, no browser,
  o endereço da imagem original na página da publicação: [{sport, player, handle, post, url_b64, credit?, photographer?}].
  Os pedidos já tratados (em autorizadas/registo.json ou falhas.json) são saltados: a fila só é escrita pelo Claude.
O que faz:
  1) descarrega a imagem original (o endereço lido na página da publicação, no browser);
  2) confirma que é uma imagem e reduz para 1600 px no lado maior;
  3) guarda em photos/autorizadas/<slug>-<id da publicação>.jpg (padel: padel/photos/autorizadas/);
  4) regista em autorizadas/registo.json: jogador, conta, publicação, crédito, data.
Só para jogadores que disseram sim no Direct (lista em claude/autorizados.md). Nunca identifica ninguém pela cara."""
import base64
import io
import json
import os
import re
import sys
import time
import unicodedata

from PIL import Image, ImageOps

ALLOWED_HOSTS = re.compile(r"^https://[a-z0-9.-]+\.(cdninstagram\.com|fbcdn\.net)/")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip("-")


class A:
    def __init__(self, e):
        self.sport = e.get("sport") or "tennis"
        self.player, self.handle, self.post = e["player"], e["handle"], e["post"]
        self.url_b64, self.credit, self.photographer = e["url_b64"], e.get("credit") or "", e.get("photographer") or ""
        self.key = key_of(e)


def key_of(e):
    import hashlib
    return hashlib.sha1((e.get("post", "") + "|" + e.get("url_b64", "")).encode()).hexdigest()[:16]


def process(a):
    url = base64.b64decode(a.url_b64 + "=" * (-len(a.url_b64) % 4)).decode().strip()
    if not ALLOWED_HOSTS.match(url):
        raise ValueError("Endereço recusado: só imagens do Instagram (cdninstagram.com / fbcdn.net).")
    m = re.search(r"instagram\.com/(?:[^/]+/)?p/([A-Za-z0-9_-]+)", a.post)
    if not m:
        raise ValueError("Link da publicação inválido.")
    post_id = m.group(1)
    handle = "@" + a.handle.lstrip("@")
    import requests
    r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    try:
        im = Image.open(io.BytesIO(r.content))
        im.load()
    except Exception:
        raise ValueError("O endereço não devolveu uma imagem.")
    print("Descarregado:", len(r.content) // 1024, "KB,", im.size)
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((1600, 1600))
    base = "padel/photos/autorizadas" if a.sport == "padel" else "photos/autorizadas"
    os.makedirs(base, exist_ok=True)
    name = f"{slug(a.player)}-{post_id}.jpg"
    fp = os.path.join(base, name)
    im.save(fp, quality=92)
    credit = a.credit.strip() or ("Photo: " + handle + (" / " + "@" + a.photographer.lstrip("@") if a.photographer else ""))
    os.makedirs("autorizadas", exist_ok=True)
    reg_fp = "autorizadas/registo.json"
    try:
        reg = json.load(open(reg_fp, encoding="utf-8"))
    except (OSError, ValueError):
        reg = []
    reg = [x for x in reg if x.get("file") != name]
    reg.append({"key": a.key, "player": a.player, "handle": handle, "sport": a.sport, "post": a.post, "file": name,
                "size": list(im.size), "credit": credit, "photographer": a.photographer or None,
                "saved": time.strftime("%Y-%m-%d %H:%M")})
    json.dump(reg, open(reg_fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Guardado:", fp, im.size, "|", credit)
    return [fp, reg_fp]


QUEUE = "autorizadas/pedidos.json"


def main():
    try:
        q = json.load(open(QUEUE, encoding="utf-8"))
    except (OSError, ValueError):
        q = []
    def _keys(fn):
        try:
            return {x.get("key") for x in json.load(open(fn, encoding="utf-8"))}
        except (OSError, ValueError):
            return set()
    seen = _keys("autorizadas/registo.json") | _keys("autorizadas/falhas.json")
    q = [e for e in q if key_of(e) not in seen]
    changed = []
    if q:
        failed = []
        for e in q:
            try:
                changed += process(A(e))
            except Exception as ex:
                print("Falhou:", e.get("player"), type(ex).__name__, ex)
                failed.append({**{k: v for k, v in e.items() if k != "url_b64"}, "key": key_of(e), "error": str(ex)[:200],
                               "at": time.strftime("%Y-%m-%d %H:%M")})
        if failed:
            fl = "autorizadas/falhas.json"
            try:
                old = json.load(open(fl, encoding="utf-8"))
            except (OSError, ValueError):
                old = []
            json.dump(old + failed, open(fl, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            changed.append(fl)
    else:
        print("Sem pedidos.")
    open(".inbox_changed", "w").write(" ".join(dict.fromkeys(changed)))


if __name__ == "__main__":
    main()
