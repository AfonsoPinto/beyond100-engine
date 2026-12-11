"""Teste: que permissões têm os tokens atuais? Só imprime nomes de permissões e um sim/não de acesso às conversas."""
import os, requests
H = "https://graph.facebook.com/v21.0"
for acc, var in (("tennis", "IG_ACCESS_TOKEN"), ("padel", "IG_ACCESS_TOKEN_PADEL")):
    t = (os.environ.get(var) or "").strip()
    if not t:
        print(acc, "sem token"); continue
    d = requests.get(f"{H}/debug_token", params={"input_token": t, "access_token": t}, timeout=60).json().get("data", {})
    sc = sorted(d.get("scopes") or [])
    print(f"{acc}: tipo={d.get('type')} expira={d.get('expires_at')} permissões={', '.join(sc)}")
    print(f"{acc}: instagram_manage_messages={'SIM' if 'instagram_manage_messages' in sc else 'NÃO'}"
          f" pages_manage_metadata={'SIM' if 'pages_manage_metadata' in sc else 'NÃO'}")
    pages = requests.get(f"{H}/me/accounts", params={"access_token": t, "fields": "id"}, timeout=60).json().get("data") or []
    for p in pages[:1]:
        r = requests.get(f"{H}/{p['id']}/conversations", params={"access_token": t, "platform": "instagram", "fields": "id", "limit": 1}, timeout=60)
        e = r.json().get("error", {})
        print(f"{acc}: ler conversas -> {'OK' if r.ok else 'erro ' + str(e.get('code')) + ' ' + str(e.get('message', ''))[:120]}")
    if not pages:
        print(f"{acc}: token não vê nenhuma página (me/accounts vazio)")
