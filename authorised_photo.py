"""Foto de um jogador que nos autorizou por mensagem (12/12/2026, Afonso: "Quero a coisa automática").
Uso (workflow authorised_photo.yml):
  python authorised_photo.py --sport tennis|padel --player "Nome" --handle @conta --post <link da publicação>
                             --url-b64 <endereço da imagem em base64> [--credit "Photo: @conta"] [--photographer @conta]
O que faz:
  1) descarrega a imagem original (o endereço lido na página da publicação, no browser);
  2) confirma que é uma imagem e reduz para 1600 px no lado maior;
  3) guarda em photos/autorizadas/<slug>-<id da publicação>.jpg (padel: padel/photos/autorizadas/);
  4) regista em photos/autorizadas/registo.json: jogador, conta, publicação, crédito, data.
Só para jogadores que disseram sim no Direct (lista em claude/autorizados.md). Nunca identifica ninguém pela cara."""
import argparse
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", choices=("tennis", "padel"), required=True)
    ap.add_argument("--player", required=True)
    ap.add_argument("--handle", required=True)
    ap.add_argument("--post", required=True)
    ap.add_argument("--url-b64", required=True)
    ap.add_argument("--credit", default="")
    ap.add_argument("--photographer", default="")
    a = ap.parse_args()
    url = base64.b64decode(a.url_b64 + "=" * (-len(a.url_b64) % 4)).decode().strip()
    if not ALLOWED_HOSTS.match(url):
        sys.exit("Endereço recusado: só imagens do Instagram (cdninstagram.com / fbcdn.net).")
    m = re.search(r"instagram\.com/(?:[^/]+/)?p/([A-Za-z0-9_-]+)", a.post)
    if not m:
        sys.exit("Link da publicação inválido.")
    post_id = m.group(1)
    handle = "@" + a.handle.lstrip("@")
    import requests
    r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    try:
        im = Image.open(io.BytesIO(r.content))
        im.load()
    except Exception:
        sys.exit("O endereço não devolveu uma imagem.")
    print("Descarregado:", len(r.content) // 1024, "KB,", im.size)
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((1600, 1600))
    base = "padel/photos/autorizadas" if a.sport == "padel" else "photos/autorizadas"
    os.makedirs(base, exist_ok=True)
    name = f"{slug(a.player)}-{post_id}.jpg"
    fp = os.path.join(base, name)
    im.save(fp, quality=92)
    credit = a.credit.strip() or ("Photo: " + handle + (" / " + "@" + a.photographer.lstrip("@") if a.photographer else ""))
    reg_fp = os.path.join(base, "registo.json")
    try:
        reg = json.load(open(reg_fp, encoding="utf-8"))
    except (OSError, ValueError):
        reg = []
    reg = [x for x in reg if x.get("file") != name]
    reg.append({"player": a.player, "handle": handle, "sport": a.sport, "post": a.post, "file": name,
                "size": list(im.size), "credit": credit, "photographer": a.photographer or None,
                "saved": time.strftime("%Y-%m-%d %H:%M")})
    json.dump(reg, open(reg_fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(".inbox_changed", "w").write(f"{fp} {reg_fp}")
    print("Guardado:", fp, im.size, "|", credit)


if __name__ == "__main__":
    main()
