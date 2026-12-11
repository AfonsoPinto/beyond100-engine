"""Teste: permissões dos tokens e acesso às conversas. Não imprime tokens nem conteúdo de mensagens."""
import os, requests
H = "https://graph.facebook.com/v21.0"
for acc, var in (("tennis", "IG_ACCESS_TOKEN"), ("padel", "IG_ACCESS_TOKEN_PADEL")):
    t = (os.environ.get(var) or "").strip()
    if not t:
        print(acc, "sem token"); continue
    d = requests.get(f"{H}/debug_token", params={"input_token": t, "access_token": t}, timeout=60).json().get("data", {})
    sc = sorted(d.get("scopes") or [])
    print(f"{acc}: permissões={', '.join(sc)}")
    pages = requests.get(f"{H}/me/accounts", params={"access_token": t, "fields": "id,access_token,instagram_business_account{username}"}, timeout=60).json().get("data") or []
    for p in pages:
        pt = p.get("access_token")
        print(f"::add-mask::{pt}")
        ig = (p.get("instagram_business_account") or {}).get("username")
        r = requests.get(f"{H}/{p['id']}/conversations", params={"access_token": pt, "platform": "instagram", "fields": "id,updated_time", "limit": 25}, timeout=60)
        j = r.json()
        if r.ok:
            print(f"{acc}: @{ig} ler conversas -> OK ({len(j.get('data') or [])} conversas visíveis)")
        else:
            e = j.get("error", {})
            print(f"{acc}: @{ig} ler conversas -> erro {e.get('code')} {str(e.get('message',''))[:140]}")
        u = requests.get(f"{H}/{(p.get('instagram_business_account') or {}).get('id', p['id'])}", params={"access_token": t, "fields": "username"}, timeout=60)
    if not pages:
        print(f"{acc}: me/accounts vazio")
