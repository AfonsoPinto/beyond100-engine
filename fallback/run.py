"""Reserva do Beyond100 no FonfasPC (14/12/2026, decisão do Afonso): quando o Claude não está ativo (sem subscrição ou no
limite semanal), faz SEM IA no Direct o essencial das tarefas do browser, com Playwright e um perfil de browser próprio
para cada conta.

Entra só quando o sinal de vida do Claude (autorizadas/heartbeat.json no repositório privado) tem mais de 6 h.
Quando o Claude volta, a reserva para sozinha.

O que faz (sem IA no Direct, por privacidade):
  - contactos: envia os textos fixos A (ténis) e B (padel) a autorizadas/contactar.json, 1 vez por dia (19h), até 20 por conta;
  - torneios: às segundas, envia o texto aprovado a autorizadas/torneios_contactar.json (máx. 3);
  - respostas: às 9h e às 19h, regista as conversas com mensagens novas em autorizadas/respostas.json como
    "por responder (reserva)" (não responde; o Claude trata delas quando voltar);
  - comentários: segunda, quarta e sexta às 16h, publica até 5 propostas de comentário do motor (ig_engage.json, Gemini
    gratuito), com os limites das regras de 13/12 (1 por dia e 3 por semana por conta de destino; 3 por semana nas grandes).
Fica de fora: Red Bull Content Pool (regras: sem robô nem IA), fotos de contas pessoais, contas em falta, respostas.

Uso (PowerShell, na pasta fallback):
  python run.py login tennis | login padel   entrar no Instagram (uma vez; és tu que escreves a palavra-passe)
  python run.py                              execução normal (o Agendador de Tarefas chama de hora a hora)
  python run.py --force                      corre mesmo com o Claude ativo (para testar)
  DRY_RUN=1 no .env                          faz tudo menos carregar em enviar/publicar (para testar)
"""
import base64
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

HERE = Path(__file__).resolve().parent
LIS = ZoneInfo("Europe/Lisbon")
REPO = "AfonsoPinto/beyond100"
STATE = HERE / "estado.json"
LOG = HERE / "reserva.log"
ACCOUNTS = {"tennis": "beyond100.tennis", "padel": "beyond100.padel"}
BIG = {"atpchallenger", "premierpadel", "wta"}

TEXT_A = ("Hi {first}! We're Beyond100 (@beyond100.tennis), a page covering Challenger and WTA 125 tennis, the players beyond "
          "the top 100. We love following your season! Would you allow us to repost some of the training and match clips you "
          "share, always crediting you in the video and the caption? Thanks and good luck in 2027!")
TEXT_B = ("Hi {first}! We're Beyond Padel (@beyond100.padel), a page covering every result of the Premier Padel and FIP tours, "
          "beyond the big names. We love following your season! Would you allow us to repost some of the training and match "
          "clips you share, always crediting you in the video and the caption? Thanks and good luck in 2027!")
TEXT_T = ("Hi! We're Beyond100 (@beyond100.tennis), a page covering Challenger and WTA 125 tennis, the players beyond the top 100. "
          "We love the clips you post from the {tournament}. Would you allow us to repost some of the match videos your team "
          "films on our Instagram, always crediting {handle} in the video and the caption? Happy to share them with our "
          "followers. Thanks!")
LIMIT = re.compile(r"try again later|tenta novamente mais tarde|tente novamente mais tarde|action blocked|ação bloqueada|"
                   r"we restrict certain activity|restringimos determinadas", re.I)
NOT_DELIVERED = re.compile(r"can.t receive your message|não pode receber|nao pode receber|isn.t receiving messages", re.I)


# ----------------------------------------------------------------------------------------------------- utilitários
def env():
    e = {}
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                e[k.strip()] = v.strip()
    e.update({k: v for k, v in os.environ.items() if k in ("GITHUB_TOKEN", "DRY_RUN", "HEADLESS")})
    return e


ENV = env()
DRY = ENV.get("DRY_RUN", "1") == "1"


def log(*a):
    line = f"{dt.datetime.now(LIS):%Y-%m-%d %H:%M} " + " ".join(str(x) for x in a)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _n(s):
    return re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")


class Repo:
    """Ler e gravar ficheiros do repositório privado pela API do GitHub (token só no .env deste PC)."""

    def __init__(self, token):
        self.h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}

    def get(self, path, default=None):
        r = requests.get(f"https://api.github.com/repos/{REPO}/contents/{path}", headers=self.h, timeout=60)
        if r.status_code == 404:
            return default, None
        r.raise_for_status()
        j = r.json()
        if j.get("content") is None or j.get("encoding") != "base64":         # ficheiros grandes (> 1 MB)
            raw = requests.get(j["download_url"], headers=self.h, timeout=120).text
        else:
            raw = base64.b64decode(j["content"]).decode("utf-8")
        return json.loads(raw), j["sha"]

    def put(self, path, data, sha, msg):
        body = {"message": msg + "\n\nCo-Authored-By: Reserva Beyond100 (FonfasPC)", "sha": sha,
                "content": base64.b64encode(json.dumps(data, ensure_ascii=False, indent=1).encode()).decode(),
                "committer": {"name": "AfonsoPinto", "email": "26894011+AfonsoPinto@users.noreply.github.com"}}
        if not sha:
            body.pop("sha")
        if DRY:
            log(f"[teste] gravaria {path}: {msg}")
            return
        r = requests.put(f"https://api.github.com/repos/{REPO}/contents/{path}", headers=self.h, json=body, timeout=60)
        if r.status_code == 409:                                                # mudou entretanto: volta a ler e tenta 1 vez
            raise RuntimeError("conflito")
        r.raise_for_status()

    def update(self, path, default, fn, msg):
        for _ in range(3):
            data, sha = self.get(path, default)
            new = fn(data)
            if new is None:
                return
            try:
                self.put(path, new, sha, msg)
                return
            except RuntimeError:
                time.sleep(3)


# ----------------------------------------------------------------------------------------------------- browser
class IG:
    def __init__(self, pw, account, headless=True):
        prof = Path(os.environ.get("LOCALAPPDATA", HERE)) / "b100-reserva" / f"perfil-{account}"
        prof.mkdir(parents=True, exist_ok=True)
        self.account = account
        self.ctx = pw.chromium.launch_persistent_context(str(prof), headless=headless, locale="pt-PT",
                                                         viewport={"width": 1280, "height": 900})
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()

    def close(self):
        self.ctx.close()

    def go(self, url):
        self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        self.page.wait_for_timeout(3500)

    def text(self):
        try:
            return self.page.inner_text("body", timeout=10000)
        except Exception:
            return ""

    def check_session(self):
        self.go("https://www.instagram.com/")
        if "/accounts/login" in self.page.url or re.search(r"\b(Log in|Iniciar sessão|Entrar)\b", self.text()[:400]):
            raise RuntimeError(f"sem sessão no Instagram ({self.account}): correr `python run.py login {self.account}`")
        if LIMIT.search(self.text()):
            raise RuntimeError("o Instagram mostrou um aviso de limite")

    def _click(self, names, timeout=4000):
        for n in names:
            loc = self.page.get_by_role("button", name=re.compile(n, re.I))
            try:
                loc.first.click(timeout=timeout)
                return True
            except Exception:
                continue
        return False

    def send_dm(self, handle, text):
        """Manda uma mensagem a @handle. Devolve 'ok', 'nao_entregue', 'nao_encontrado' ou 'limite'."""
        h = handle.lstrip("@")
        self.go(f"https://www.instagram.com/{h}/")
        if re.search(r"Sorry, this page isn.t available|Esta página não está disponível", self.text()):
            return "nao_encontrado"
        if not self._click([r"^message$", r"^mensagem$", r"^enviar mensagem$"]):
            return "nao_entregue"                                                  # sem botão: não aceita mensagens de quem não segue
        self.page.wait_for_timeout(5000)
        self._click([r"^not now$", r"^agora não$"], timeout=1500)                   # aviso de notificações
        box = self.page.get_by_role("textbox").last
        try:
            box.click(timeout=8000)
        except Exception:
            return "nao_entregue"
        if DRY:
            log(f"[teste] escreveria a {handle}: {text[:60]}…")
            return "ok"
        box.type(text, delay=15)
        self.page.keyboard.press("Enter")
        self.page.wait_for_timeout(5000)
        t = self.text()
        if LIMIT.search(t):
            return "limite"
        if NOT_DELIVERED.search(t):
            return "nao_entregue"
        return "ok" if text[:40] in t else "nao_entregue"

    def inbox(self):
        """Conversas cuja última mensagem não é nossa (pré-visualização)."""
        out = []
        for url in ("https://www.instagram.com/direct/inbox/", "https://www.instagram.com/direct/requests/"):
            self.go(url)
            rows = self.page.evaluate("""() => [...document.querySelectorAll('div[role="button"], a[href*="/direct/t/"]')]
                .map(e => e.innerText.trim()).filter(t => t && t.split('\\n').length >= 2 && t.length < 300)""")
            for r in rows:
                lines = [x for x in r.split("\n") if x.strip()]
                name, prev = lines[0], " ".join(lines[1:])
                if re.match(r"^(Tu|You|Você):", prev) or NOT_DELIVERED.search(prev) or name in (ACCOUNTS[self.account],):
                    continue
                if re.search(r"Ativ|Active|Seen|Visto", prev) and len(lines) <= 2:
                    continue
                out.append({"de": name, "recebido": prev[:200], "pedido": "requests" in url})
        seen, uniq = set(), []
        for o in out:
            k = (o["de"], o["recebido"])
            if k not in seen:
                seen.add(k)
                uniq.append(o)
        return uniq

    def comment(self, permalink, text):
        self.go(permalink)
        if LIMIT.search(self.text()):
            return "limite"
        box = self.page.locator("textarea").first
        try:
            box.click(timeout=8000)
        except Exception:
            return "sem_caixa"
        if DRY:
            log(f"[teste] comentaria em {permalink}: {text}")
            return "ok"
        box.type(text, delay=20)
        if not self._click([r"^post$", r"^publicar$"]):
            self.page.keyboard.press("Enter")
        self.page.wait_for_timeout(5000)
        t = self.text()
        if LIMIT.search(t):
            return "limite"
        return "ok" if text[:25] in t else "sem_confirmacao"


# ----------------------------------------------------------------------------------------------------- tarefas
def claude_active(repo):
    hb, _ = repo.get("autorizadas/heartbeat.json", {})
    try:
        at = dt.datetime.fromisoformat((hb or {}).get("at", "").replace("Z", "+00:00"))
    except ValueError:
        return False
    if at.tzinfo is None:
        at = at.replace(tzinfo=dt.timezone.utc)
    age = (dt.datetime.now(dt.timezone.utc) - at).total_seconds() / 3600
    log(f"Sinal de vida do Claude há {age:.1f} h")
    return age <= 6


def due(state, job, hours, days=None, once_per="day"):
    now = dt.datetime.now(LIS)
    if now.hour not in hours or (days is not None and now.weekday() not in days):
        return False
    key = now.strftime("%Y-%m-%d") + (f"-{now.hour}" if once_per == "hour" else "")
    return state.get(job) != key


def mark(state, job, once_per="day"):
    now = dt.datetime.now(LIS)
    state[job] = now.strftime("%Y-%m-%d") + (f"-{now.hour}" if once_per == "hour" else "")
    save_state(state)


def job_contacts(pw, repo):
    todo, _ = repo.get("autorizadas/contactar.json", {})
    done, _ = repo.get("autorizadas/contactados.json", {"tennis": [], "padel": []})
    for acc in ("tennis", "padel"):
        sent_set = {h.lower() for h in done.get(acc) or []}
        pend = [(h, e) for h, e in (todo or {}).items() if e.get("sport") == acc and h.lower() not in sent_set][:20]
        if not pend:
            continue
        ig = IG(pw, acc)
        try:
            ig.check_session()
            sent = []
            for h, e in pend:
                first = (e.get("player") or "").split()[0] if e.get("player") else "there"
                r = ig.send_dm(h, (TEXT_A if acc == "tennis" else TEXT_B).format(first=first))
                log(f"Contacto {acc} {h}: {r}")
                if r == "limite":
                    break
                sent.append(h)
                time.sleep(90)
            if sent:
                repo.update("autorizadas/contactados.json", {"tennis": [], "padel": []},
                            lambda d: {**d, acc: sorted(set(d.get(acc) or []) | set(sent))}, f"Reserva: {len(sent)} contactos ({acc})")
        finally:
            ig.close()


def job_tournaments(pw, repo):
    todo, _ = repo.get("autorizadas/torneios_contactar.json", [])
    done, _ = repo.get("autorizadas/torneios_contactados.json", [])
    pend = [t for t in todo or [] if t.get("handle") and t["handle"].lower() not in {x.lower() for x in done or []}][:3]
    if not pend:
        return
    ig = IG(pw, "tennis")
    try:
        ig.check_session()
        sent = []
        for t in pend:
            r = ig.send_dm(t["handle"], TEXT_T.format(tournament=t.get("tournament") or t.get("label") or "tournament", handle=t["handle"]))
            log(f"Torneio {t['handle']}: {r}")
            if r == "limite":
                break
            sent.append(t["handle"])
            time.sleep(90)
        if sent:
            repo.update("autorizadas/torneios_contactados.json", [], lambda d: list(dict.fromkeys((d or []) + sent)),
                        f"Reserva: pedidos a {len(sent)} torneios")
    finally:
        ig.close()


def job_inbox(pw, repo):
    new = []
    for acc in ("tennis", "padel"):
        ig = IG(pw, acc)
        try:
            ig.check_session()
            for c in ig.inbox():
                new.append({"conta": "@" + ACCOUNTS[acc], "de": c["de"], "@": "", "recebido": c["recebido"],
                            "resposta": "por responder (reserva)", "data": dt.datetime.now(LIS).strftime("%Y-%m-%d %H:%M")})
        finally:
            ig.close()
    if not new:
        return

    def add(d):
        d = d or []
        have = {(x.get("conta"), x.get("de"), x.get("recebido")) for x in d}
        fresh = [x for x in new if (x["conta"], x["de"], x["recebido"]) not in have]
        if not fresh:
            return None
        log(f"Respostas: {len(fresh)} conversas novas registadas (por responder)")
        return d + fresh
    repo.update("autorizadas/respostas.json", [], add, "Reserva: conversas por responder")


def job_comments(pw, repo):
    eng, _ = repo.get("ig_engage.json", {})
    hist = eng.get("history") or []
    now = dt.datetime.now(dt.timezone.utc)

    def count(target, days):
        n = 0
        for h in hist:
            try:
                at = dt.datetime.fromisoformat(h["at"]).replace(tzinfo=dt.timezone.utc)
            except (KeyError, ValueError):
                continue
            if h.get("target") == target and h.get("kind") == "comment" and now - at <= dt.timedelta(days=days):
                n += 1
        return n
    used = {h.get("permalink") for h in hist}
    players = {(h.get("player") or "").lower() for h in hist if h.get("at", "") >= (now - dt.timedelta(days=2)).isoformat()[:16]}
    picks, targets = [], {}
    for p in eng.get("proposals") or []:
        if p.get("kind") != "comment" or p.get("permalink") in used or not p.get("text"):
            continue
        t = p.get("target")
        if count(t, 1) + targets.get(t, 0) >= 1 or count(t, 7) + targets.get(t, 0) >= 3:
            continue
        if (p.get("player") or "").lower() in players and p.get("player"):
            continue
        words = len(p["text"].split())
        if not 3 <= words <= 12 or _n(p["text"]) in _n(p.get("caption") or ""):
            continue                                                            # regras de 13/12: 3–12 palavras, nunca repetir a legenda
        picks.append(p)
        targets[t] = targets.get(t, 0) + 1
        if len(picks) >= 5:
            break
    if not picks:
        return
    done = []
    for acc in ("tennis", "padel"):
        mine = [p for p in picks if p.get("account") == acc]
        if not mine:
            continue
        ig = IG(pw, acc)
        try:
            ig.check_session()
            for p in mine:
                r = ig.comment(p["permalink"], p["text"])
                log(f"Comentário {acc} @{p.get('target')}: {r} — {p['text']}")
                if r == "limite":
                    break
                if r == "ok":
                    done.append({"at": now.isoformat()[:16], "account": acc, "kind": "comment", "target": p.get("target"),
                                 "permalink": p["permalink"], "comment_id": None, "player": p.get("player"), "text": p["text"],
                                 "via": "reserva"})
                time.sleep(120)
        finally:
            ig.close()
    if done:
        repo.update("ig_engage.json", {}, lambda d: {**d, "history": (d.get("history") or []) + done},
                    f"Reserva: {len(done)} comentários")


def login(account):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ig = IG(pw, account, headless=False)
        ig.go("https://www.instagram.com/accounts/login/")
        print(f"Entra na conta @{ACCOUNTS[account]} na janela que abriu (és tu que escreves a palavra-passe).")
        input("Quando a página inicial do Instagram aparecer, carrega em Enter aqui... ")
        ig.close()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "login":
        return login(sys.argv[2])
    if not ENV.get("GITHUB_TOKEN"):
        log("Falta o GITHUB_TOKEN no ficheiro .env (ver README).")
        return
    repo = Repo(ENV["GITHUB_TOKEN"])
    if "--force" not in sys.argv and claude_active(repo):
        return
    now = dt.datetime.now(LIS)
    if not 9 <= now.hour <= 22 and "--force" not in sys.argv:
        return
    from playwright.sync_api import sync_playwright
    st = load_state()
    jobs = [("respostas", job_inbox, {9, 19}, None), ("contactos", job_contacts, {19}, None),
            ("torneios", job_tournaments, {16, 17, 18}, {0}), ("comentarios", job_comments, {16, 17}, {0, 2, 4})]
    with sync_playwright() as pw:
        for name, fn, hours, days in jobs:
            if "--force" in sys.argv and name in sys.argv:
                hours, days = set(range(24)), None
            if not due(st, name, hours, days):
                continue
            log(f"== {name}" + (" (teste: nada é enviado)" if DRY else ""))
            try:
                fn(pw, repo)
                mark(st, name)
            except Exception as e:
                log(f"{name}: falhou ({type(e).__name__}: {str(e)[:200]})")
                if "limite" in str(e):
                    break


if __name__ == "__main__":
    main()
