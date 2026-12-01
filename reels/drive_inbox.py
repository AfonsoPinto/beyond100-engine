"""Vídeos do Red Bull Content Pool através de uma pasta do Google Drive (1/12/2026, Afonso).

O Afonso descarrega no RBCP (na conta dele, à mão) um vídeo recente e bom, e põe-o numa pasta do Drive partilhada com a conta de
serviço do Google (a mesma do Search Console, segredo GSC_KEY). Aqui (no GitHub, sem Claude):
  - lista os vídeos que a conta de serviço vê (só o que lhe foi partilhado) e descarrega os novos;
  - o torneio sai do nome do ficheiro (ex.: "Mexico Major.mp4"); se não der, é o último torneio Premier acabado (até 10 dias);
  - entrega-os ao reels.rbcp_video, que faz o Reel (grafismo em Python/ffmpeg, SEM IA: regra "AI Prohibition" do RBCP),
    com o crédito "© Red Bull Media House" e a licença "NEWS Use" de 7 dias a contar do dia em que o ficheiro chegou ao Drive.
Precisa da Google Drive API ligada no projeto da conta de serviço. Sem GSC_KEY ou sem acesso, não faz nada.
"""
import datetime as dt
import json
import os
import re

SCOPE = "https://www.googleapis.com/auth/drive.readonly"
API = "https://www.googleapis.com/drive/v3/files"


def _token():
    raw = os.environ.get("GSC_KEY")
    if not raw:
        return None
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
        cred = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=[SCOPE])
        cred.refresh(Request())
        return cred.token
    except Exception as e:
        print("Drive: sem acesso", type(e).__name__)
        return None


def _event_for(name):
    """Nome do torneio a partir do nome do ficheiro; senão o último Premier acabado nos últimos 10 dias."""
    from padel import rbcp
    tours = rbcp._load("padel/data/tournaments.json", {})
    base = re.sub(r"\.[A-Za-z0-9]+$", "", name or "")
    today = dt.date.today().isoformat()
    lim = (dt.date.today() - dt.timedelta(days=10)).isoformat()
    big = [t for t in tours.values() if (t.get("level") or "").lower() in {"major", "p1", "p2", "finals"}
           and lim <= (t.get("end_date") or "") <= today]
    for t in sorted(big, key=lambda t: t.get("end_date") or "", reverse=True):
        if rbcp.same_event({"event": base}, t.get("name")):
            return t.get("name")
    return (sorted(big, key=lambda t: t.get("end_date") or "")[-1:] or [{}])[0].get("name")


def items():
    """Itens no formato do video_inbox (com 'local' = ficheiro já descarregado). Só os vídeos dos últimos 7 dias."""
    import requests
    tok = _token()
    if not tok:
        return []
    h = {"Authorization": f"Bearer {tok}"}
    since = (dt.datetime.utcnow() - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        r = requests.get(API, headers=h, timeout=30, params={
            "q": f"mimeType contains 'video/' and trashed = false and createdTime > '{since}'",
            "fields": "files(id,name,createdTime,size)", "orderBy": "createdTime desc", "pageSize": 20,
            "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"})
        if r.status_code != 200:
            print("Drive: a listagem falhou", r.status_code, (r.json().get("error") or {}).get("message", "")[:120] if r.headers.get("content-type", "").startswith("application/json") else "")
            return []
        files = r.json().get("files") or []
    except Exception as e:
        print("Drive: a listagem falhou", type(e).__name__)
        return []
    print(f"Drive: {len(files)} vídeo(s) dos últimos 7 dias na pasta partilhada.")
    out = []
    os.makedirs("_reel", exist_ok=True)
    from reels import make as rm
    done = set(rm.load().get("done") or [])
    for f in files:
        pid = "D" + re.sub(r"[^A-Za-z0-9]", "", f["id"])[:16]
        if f"rbcp-{pid}" in done:
            continue
        if int(f.get("size") or 0) > 400e6:
            print(f"Drive: {f['name']} é demasiado grande (> 400 MB), ignorado."); continue
        ev = _event_for(f.get("name"))
        if not ev:
            print(f"Drive: {f['name']}: não sei de que torneio é (põe o nome do torneio no nome do ficheiro)."); continue
        path = os.path.join("_reel", pid + ".mp4")
        try:
            with requests.get(f"{API}/{f['id']}", headers=h, params={"alt": "media", "supportsAllDrives": "true"}, stream=True, timeout=600) as d:
                d.raise_for_status()
                with open(path, "wb") as o:
                    for ch in d.iter_content(1 << 20):
                        o.write(ch)
        except Exception as e:
            print(f"Drive: download de {f['name']} falhou ({type(e).__name__})"); continue
        out.append({"productId": pid, "title": f.get("name"), "event": ev, "downloaded": f["createdTime"][:10], "local": path})
        print(f"Drive: {f['name']} -> {ev}")
    return out
