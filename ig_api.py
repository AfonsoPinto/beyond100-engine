"""Publicação no Instagram pela API oficial da Meta (3/12/2026: migração do Make para a API, pedido do Afonso).

Tokens de sistema (não expiram), um por conta, nos segredos do GitHub:
  IG_ACCESS_TOKEN        -> @beyond100.tennis  (app "Beyond100", portfólio beyond100.tennis)
  IG_ACCESS_TOKEN_PADEL  -> @beyond100.padel   (app "Beyond100 Padel", portfólio Beyond Padel)
O identificador da conta do Instagram descobre-se pelo próprio token (página de Facebook -> conta do Instagram).
IG_BACKEND=make volta a mandar tudo pelo Make (reserva, enquanto o Make não for desligado).

Funções: available, publish_image, publish_carousel, publish_story, publish_reel, check.
Todas devolvem o id da publicação ou levantam IGError com a mensagem da Meta (sem o token).
"""
import json
import os
import time

import requests

HOST = "https://graph.facebook.com"
VER = os.environ.get("IG_GRAPH_VERSION", "v21.0")
TOKENS = {"tennis": "IG_ACCESS_TOKEN", "padel": "IG_ACCESS_TOKEN_PADEL"}
USERNAMES = {"tennis": "beyond100.tennis", "padel": "beyond100.padel"}
_IDS = {}


class IGError(RuntimeError):
    pass


def _tok(account):
    return (os.environ.get(TOKENS.get(account, "")) or "").strip()


def available(account):
    """Há token para esta conta e a reserva do Make não está escolhida."""
    return bool(_tok(account)) and (os.environ.get("IG_BACKEND") or "api").strip().lower() != "make"


def _req(method, path, account, **params):
    params["access_token"] = _tok(account)
    url = f"{HOST}/{VER}/{path.lstrip('/')}"
    for attempt in range(3):
        try:
            r = requests.request(method, url, params=params if method == "GET" else None,
                                 data=params if method != "GET" else None, timeout=90)
        except requests.RequestException as e:
            if attempt == 2:
                raise IGError(f"sem ligação à Meta ({type(e).__name__})")
            time.sleep(5)
            continue
        try:
            js = r.json()
        except ValueError:
            js = {}
        if r.status_code >= 500 and attempt < 2:
            time.sleep(5)
            continue
        if r.status_code >= 400 or "error" in js:
            err = js.get("error") or {}
            msg = err.get("error_user_msg") or err.get("message") or f"HTTP {r.status_code}"
            raise IGError(f"{msg} (código {err.get('code', r.status_code)})"[:300])
        return js
    raise IGError("a Meta não respondeu")


def user_id(account):
    if account in _IDS:
        return _IDS[account]
    pages = _req("GET", "me/accounts", account, fields="instagram_business_account{id,username}").get("data") or []
    igs = [p.get("instagram_business_account") or {} for p in pages]
    igs = [x for x in igs if x.get("id")]
    pick = next((x for x in igs if x.get("username") == USERNAMES.get(account)), igs[0] if igs else None)
    if not pick:
        raise IGError("o token não vê nenhuma conta do Instagram")
    _IDS[account] = pick["id"]
    return pick["id"]


def _wait(account, cid, minutes=6):
    """Espera que o contentor fique pronto (imagens: segundos; vídeos: até alguns minutos)."""
    end = time.time() + minutes * 60
    while True:
        st = _req("GET", cid, account, fields="status_code,status")
        code = st.get("status_code")
        if code in (None, "FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise IGError(f"a Meta não aceitou o ficheiro: {st.get('status') or code}")
        if time.time() > end:
            raise IGError("o Instagram demorou demasiado a processar o ficheiro")
        time.sleep(8)


def _publish(account, cid):
    _wait(account, cid)
    return _req("POST", f"{user_id(account)}/media_publish", account, creation_id=cid).get("id")


def _with_collab(account, p, collaborators):
    """15/12/2026 (Afonso: "boa ideia"): posts em colaboração com os jogadores e torneios que nos autorizaram — o post
    aparece também no perfil deles quando aceitam o convite. Máx. 3 contas. Se a Meta recusar o convite (conta privada,
    errada ou sem colaborações), o post sai sem ele."""
    cols = [c.lstrip("@") for c in (collaborators or []) if c][:3]
    if cols and os.environ.get("COLLAB", "1") == "1":
        try:
            return _req("POST", f"{user_id(account)}/media", account, **p, collaborators=json.dumps(cols))["id"], cols
        except IGError as e:
            print(f"Colaboração recusada ({', '.join(cols)}): {str(e)[:120]}; publica sem ela.")
    return _req("POST", f"{user_id(account)}/media", account, **p)["id"], []


LAST_COLLAB = []                                  # colaboradores convidados no último post (para registo)


def publish_image(account, image_url, caption, user_tags=None, collaborators=None):
    global LAST_COLLAB
    p = {"image_url": image_url, "caption": caption or ""}
    if user_tags:
        p["user_tags"] = user_tags
    cid, LAST_COLLAB = _with_collab(account, p, collaborators)
    return _publish(account, cid)


def publish_carousel(account, image_urls, caption, item_tags=None):
    """item_tags (16/12/2026): lista com o JSON de user_tags de cada slide (ou None)."""
    kids = []
    for i, u in enumerate(image_urls[:10]):
        t = (item_tags or [None] * 10)[i] if i < len(item_tags or []) else None
        p = {"image_url": u, "is_carousel_item": "true"}
        if t:
            p["user_tags"] = t
        try:
            kids.append(_req("POST", f"{user_id(account)}/media", account, **p)["id"])
        except IGError as e:
            if not t:
                raise
            so = [x for x in (json.loads(t) if isinstance(t, str) else t) if x.get("y") != 0.88]      # 24/12/2026: y 0.88 = fanpage; tenta só com os atletas
            if so and len(so) < len(json.loads(t) if isinstance(t, str) else t):
                try:
                    kids.append(_req("POST", f"{user_id(account)}/media", account, image_url=u, is_carousel_item="true", user_tags=json.dumps(so))["id"])
                    continue
                except IGError as e2:
                    e = e2
            print(f"Carrossel: marcações recusadas no slide {i + 1} ({e}); sai sem elas.")
            kids.append(_req("POST", f"{user_id(account)}/media", account, image_url=u, is_carousel_item="true")["id"])
    for k in kids:
        _wait(account, k)
    cid = _req("POST", f"{user_id(account)}/media", account, media_type="CAROUSEL", children=",".join(kids), caption=caption or "")["id"]
    return _publish(account, cid)


def publish_story(account, image_url=None, video_url=None, user_tags=None):
    p = {"media_type": "STORIES"}
    p.update({"video_url": video_url} if video_url else {"image_url": image_url})
    if user_tags:
        p["user_tags"] = json.dumps(user_tags) if not isinstance(user_tags, str) else user_tags
    cid = _req("POST", f"{user_id(account)}/media", account, **p)["id"]
    return _publish(account, cid)


def publish_reel(account, video_url, caption, share_to_feed=True, thumb_offset_ms=1500, user_tags=None, collaborators=None):
    """thumb_offset_ms: frame da capa. Sem ele a API usa o 1.º frame, que nos nossos Reels é preto (fade-in).
    user_tags (14/12/2026): lista de nomes de conta a marcar no Reel (sem @)."""
    p = dict(media_type="REELS", video_url=video_url, caption=caption or "",
             share_to_feed="true" if share_to_feed else "false", thumb_offset=str(int(thumb_offset_ms)))
    if user_tags:
        p["user_tags"] = json.dumps([{"username": u.lstrip("@")} for u in user_tags])
    global LAST_COLLAB
    cid, LAST_COLLAB = _with_collab(account, p, collaborators)
    return _publish(account, cid)


def check(account):
    """Teste sem publicar: o token funciona e vê a conta certa? Devolve (ok, mensagem)."""
    try:
        uid = user_id(account)
        info = _req("GET", uid, account, fields="username,media_count")
        return True, f"@{info.get('username')} ({info.get('media_count')} publicações)"
    except IGError as e:
        return False, str(e)


if __name__ == "__main__":
    for a in TOKENS:
        if _tok(a):
            print(a, *check(a))
        else:
            print(a, "sem token")
