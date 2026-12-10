"""Propostas de comentários e respostas no Instagram, sem PC ligado (8/12/2026, pedido do Afonso).

Corre no GitHub Actions (passo do update.yml) e usa só a API oficial da Meta e o modelo de texto do llm.py (Gemini gratuito).

  scan  (1x por dia, a partir de ENGAGE_HOUR, hora de Lisboa)
        1. Respostas: para cada comentário por responder (ig_comments.json), escreve uma proposta de resposta.
        2. Comentários: lê as publicações recentes das contas-alvo pela Business Discovery da Meta (só leitura) e escreve
           propostas de comentário. Grava tudo em ig_engage.json; o painel (/admin/) mostra-as para aprovar.
  send  (de hora a hora)
        Publica as RESPOSTAS aprovadas no painel (ig_engage_ok.json) pela API (POST /{comment-id}/replies).
        Os COMENTÁRIOS em publicações de outras contas não têm API oficial: ficam "à espera" para o Claude os publicar no
        browser (conversa diária dos comentários) ou para o Afonso os copiar à mão e marcar "Já publiquei" no painel.

Nada sai sem aprovação. Regras (de claude/instagram-comentarios.md, 8/12/2026): até 8 propostas por dia, no máximo 3 por
conta nossa, 2 por conta de destino, 1 por jogador a cada 7 dias, publicações das últimas 36 h (primeiro as de menos de
6 h e com poucos comentários), 2 a 8 palavras, maiúscula no início, sem ponto final, no máximo 1 emoji, sem gírias,
frases feitas, travessões, hashtags, links ou menções. Vídeos: comentar só o que diz a legenda (o modelo não vê o vídeo).
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time

import ig_api
import llm

STATE = "ig_engage.json"        # propostas + histórico (repositório privado)
OK_FILE = "ig_engage_ok.json"   # aprovações do painel: {id: {"text": ..., "state": "ok" | "done" | "no"}}
COMMENTS = "ig_comments.json"   # comentários por responder (ig_comments.py)

TARGETS = {   # conta nossa -> contas-alvo (só contas profissionais; a Business Discovery não lê contas pessoais)
    "tennis": ["atpchallenger", "worldtennis_tour", "nextgenfinals", "wta"],
    "padel": ["premierpadel", "padelfip", "premierpadelfinals", "fipfinals"],
}
MAX_DAY = 8
MAX_PER_ACCOUNT = 3
MAX_PER_TARGET = 2
PLAYER_DAYS = 7
MAX_AGE_H = 36
FRESH_H = 6
IGNORE_COMMENTS = {"18113056493575521"}   # GIF de @lijin150: o Afonso pediu para não responder (3/12/2026)

BANNED = re.compile(r"\b(lol|lmao|omg|bro|something else|deserves?|keeps? climbing|what a run|one to watch|goat)\b", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿\U0001F1E6-\U0001F1FF]")
EXAMPLES = ["Meléndez and Luna 👏👏", "Claudia going up and up", "No way that ball came back", "Doubles at the net is pure reflexes",
            "Back to back quarters for Faurel 👏", "First Challenger title at 19 for Mees Rottgering"]

SYSTEM = """You write short Instagram comments for {handle}, a fan account about professional {sport} beyond the top 100.
Voice: a knowledgeable fan of the circuit, warm and natural, matching a polished brand account.
Hard rules for every comment:
- 2 to 8 words, in English. Start with a capital letter; capitalise proper names. No full stop at the end.
- At most one emoji (or none). No hashtags, no links, no @mentions, no dashes, no questions asking for follows.
- No slang (lol, omg, bro), no clichés (something else, deserves, keeps climbing, what a run, one to watch).
- Never negative. Nothing about private life, unofficial injuries or betting.
- Use ONLY facts written in the caption. Never guess names: use a player name only if it is written in the caption.
- For videos you cannot see the video: comment only on what the caption says, never describe a point or a shot.
- Do not repeat the sentence structure of the recent comments listed in "recent".
- {wta}
Examples of the right style: {examples}
Reply ONLY with JSON: a list of objects {{"i": <post index>, "text": "<comment>", "player": "<main player named in the caption or empty>"}}.
Pick at most {n} posts: the ones where a short fan comment fits best. Skip posts that are ads, ticket sales only, or have no clear subject."""

REPLY_SYSTEM = """You reply, as the brand account {handle}, to comments people left on our own Instagram posts about {sport}.
Rules: 2 to 10 words, English, warm and natural; start with a capital letter; no full stop at the end; at most one emoji;
no hashtags, links, @mentions or dashes; never negative; use only facts in the post caption. If the comment is spam,
abusive, only a sticker/GIF or empty, answer with an empty text.
Reply ONLY with JSON: {{"text": "<reply or empty>"}}"""


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def _lisbon_now():
    from zoneinfo import ZoneInfo
    return _now().astimezone(ZoneInfo("Europe/Lisbon"))


def _ts(s):
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00").replace("+0000", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)   # datas gravadas por nós: UTC sem fuso


def shortcode(url):
    m = re.search(r"/(?:p|reel|tv)/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else (url or "")


def pid(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def check_text(t, max_words=8):
    """Devolve o texto limpo se cumpre as regras de escrita, senão None (rede de segurança sobre o modelo)."""
    t = re.sub(r"\s+", " ", (t or "").strip().strip('"').strip())
    t = t.rstrip(".").rstrip()
    if not t or not t[0].isupper():
        return None
    words = [w for w in t.split() if not EMOJI.fullmatch(w)]
    if not 2 <= len(words) <= max_words:
        return None
    if len(EMOJI.findall(t)) > 1 and len(set(EMOJI.findall(t))) > 1:   # um emoji (pode repetir-se, ex.: 👏👏)
        return None
    if len(EMOJI.findall(t)) > 2:
        return None
    if BANNED.search(t) or re.search(r"[#@—–]|https?:|www\.| - ", t):
        return None
    return t


def _ask(system, data, feature, max_tokens=600):
    if not llm.key():
        return None
    llm.PRIORITY = "low"
    try:
        r = llm.post("https://api.anthropic.com/v1/messages",
                     headers={"x-api-key": llm.key() or "", "anthropic-version": "2023-06-01", "content-type": "application/json"},
                     json={"model": os.environ.get("ENGAGE_MODEL") or "claude-haiku-5-5", "max_tokens": max_tokens, "system": system,
                           "_feature": feature, "messages": [{"role": "user", "content": json.dumps(data, ensure_ascii=False)}]},
                     timeout=90)
    except Exception as e:   # noqa: BLE001 (nunca parar o update por causa disto)
        print(f"Comentários: IA indisponível ({type(e).__name__}).")
        return None
    if r.status_code >= 400:
        print(f"Comentários: IA indisponível ({r.status_code}).")
        return None
    t = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip()
    t = re.sub(r"^```(?:json)?|```$", "", t.strip()).strip()
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except ValueError:
            print(f"Comentários: resposta da IA ilegível ({t[:120]!r}).")
            return None


def discover(account, target, limit=8):
    """Publicações recentes de outra conta profissional (Business Discovery: só leitura)."""
    uid = ig_api.user_id(account)
    f = f"business_discovery.username({target}){{media.limit({limit}){{id,caption,timestamp,permalink,media_type,comments_count,like_count}}}}"
    js = ig_api._req("GET", uid, account, fields=f)
    return ((js.get("business_discovery") or {}).get("media") or {}).get("data") or []


def recent_history(st, days):
    lim = _now() - dt.timedelta(days=days)
    return [h for h in st.get("history", []) if (_ts(h.get("at", "")) or lim) >= lim]


def candidates(account, st, now=None, fetch=discover):
    """Publicações das contas-alvo que cumprem as regras de idade e de repetição, ordenadas (frescas e com poucos comentários primeiro)."""
    now = now or _now()
    done = {shortcode(h.get("permalink")) for h in st.get("history", [])} | {shortcode(p.get("permalink")) for p in st.get("proposals", [])}
    out = []
    for target in TARGETS[account]:
        try:
            media = fetch(account, target)
        except ig_api.IGError as e:
            print(f"Comentários: @{target} ilegível ({e}).")
            continue
        for m in media:
            t = _ts(m.get("timestamp", ""))
            if not t or (now - t).total_seconds() > MAX_AGE_H * 3600 or shortcode(m.get("permalink")) in done:
                continue
            age = (now - t).total_seconds() / 3600
            out.append({"target": target, "media_id": m.get("id"), "permalink": m.get("permalink"), "type": m.get("media_type"),
                        "caption": (m.get("caption") or "")[:600], "age_h": round(age, 1), "comments": m.get("comments_count") or 0})
    out.sort(key=lambda c: (c["age_h"] > FRESH_H, c["comments"], c["age_h"]))
    return out[:14]


def pick(account, cands, st, ask=_ask):
    """Pede ao modelo os comentários e aplica as regras de volume por código (o modelo só escreve)."""
    if not cands:
        print(f"Comentários {account}: nenhuma publicação candidata (últimas {MAX_AGE_H} h, ainda não comentadas).")
        return []
    recent = recent_history(st, PLAYER_DAYS)
    players = {(h.get("player") or "").strip().lower() for h in recent if h.get("player")}
    today = _now().date().isoformat()
    per_target = {}
    for h in st.get("history", []) + st.get("proposals", []):
        if (h.get("at") or h.get("created") or "")[:10] == today:
            per_target[h.get("target")] = per_target.get(h.get("target"), 0) + 1
    data = {"posts": [{"i": i, "account": "@" + c["target"], "type": c["type"], "hours_ago": c["age_h"], "caption": c["caption"]}
                      for i, c in enumerate(cands)],
            "recent": [h.get("text") for h in recent][-15:]}
    sport = "tennis" if account == "tennis" else "padel"
    wta = ("For @wta posts, only comment if the caption is about a WTA 125 event or a player outside the top 100; otherwise skip."
           if account == "tennis" else "Padel is always doubles; a pair is two names joined by a slash.")
    res = ask(SYSTEM.format(handle="@" + ig_api.USERNAMES[account], sport=sport, wta=wta, examples=" · ".join(EXAMPLES), n=MAX_PER_ACCOUNT),
              data, "ig_engage") or []
    if isinstance(res, dict):            # 9/12/2026: o Gemini às vezes embrulha a lista num objeto ({"comments": [...]})
        res = next((v for v in res.values() if isinstance(v, list)), [res] if "i" in res else [])
    print(f"Comentários {account}: {len(cands)} publicações candidatas, {len(res) if isinstance(res, list) else 0} escolhidas pela IA.")
    out = []
    for r in res if isinstance(res, list) else []:
        try:
            c = cands[int(r.get("i"))]
        except (TypeError, ValueError, IndexError):
            continue
        text = check_text(r.get("text"))
        player = (r.get("player") or "").strip()
        if not text:
            print(f"Comentários: texto recusado pelas regras de escrita ({str(r.get('text'))[:80]!r}).")
        if not text or (player and player.lower() in players) or per_target.get(c["target"], 0) >= MAX_PER_TARGET:
            continue
        if player and player.lower() not in c["caption"].lower():   # nome que não está na legenda: recusado
            continue
        per_target[c["target"]] = per_target.get(c["target"], 0) + 1
        if player:
            players.add(player.lower())
        out.append({"id": pid("c", account, shortcode(c["permalink"])), "kind": "comment", "account": account, "target": c["target"],
                    "media_id": c["media_id"], "permalink": c["permalink"], "type": c["type"], "caption": c["caption"][:300],
                    "player": player, "text": text, "created": _now().isoformat()[:16], "status": "proposed"})
        if len(out) >= MAX_PER_ACCOUNT:
            break
    return out


def replies(st, ask=_ask):
    pend = _load(COMMENTS, {}).get("pending") or []
    have = {p.get("comment_id") for p in st.get("proposals", [])} | {h.get("comment_id") for h in st.get("history", [])}
    out = []
    for c in pend:
        if c.get("comment_id") in IGNORE_COMMENTS | have or not (c.get("text") or "").strip():
            continue   # sem texto = sticker/GIF: não se responde
        acc = c.get("account")
        r = ask(REPLY_SYSTEM.format(handle="@" + ig_api.USERNAMES.get(acc, ""), sport="tennis" if acc == "tennis" else "padel"),
                {"comment": c.get("text"), "from": c.get("user"), "post_caption": c.get("post_caption")}, "ig_reply", 200) or {}
        text = check_text(r.get("text") if isinstance(r, dict) else None, max_words=10)
        if not text:
            continue
        out.append({"id": pid("r", c["comment_id"]), "kind": "reply", "account": acc, "target": c.get("user"), "comment_id": c["comment_id"],
                    "comment": c.get("text"), "permalink": c.get("post"), "caption": c.get("post_caption"), "text": text,
                    "created": _now().isoformat()[:16], "status": "proposed"})
    return out


def scan(force=False):
    st = _load(STATE, {"day": "", "proposals": [], "history": []})
    day = _lisbon_now().date().isoformat()
    hour = int(os.environ.get("ENGAGE_HOUR") or "15")
    if not force and (st.get("day") == day or _lisbon_now().hour < hour):
        return 0
    if os.environ.get("ENGAGE_ENABLED", "1") != "1":
        print("Comentários: propostas desligadas (ENGAGE_ENABLED).")
        return 0
    # as propostas não aprovadas de dias anteriores caducam (publicações com mais de 36 h)
    st["proposals"] = [p for p in st.get("proposals", []) if p.get("status") == "waiting"
                       and (_now() - (_ts(p.get("created", "")) or _now())).days < 2]
    new = replies(st)
    for acc in ("tennis", "padel"):
        if not ig_api._tok(acc):
            continue
        room = min(MAX_PER_ACCOUNT, MAX_DAY - len(new))
        if room <= 0:
            break
        new += pick(acc, candidates(acc, st), st)[:room]
    st["proposals"] += new
    st["day"] = day
    st["updated"] = _now().isoformat()[:16]
    _save(STATE, st)
    print(f"Comentários: {len(new)} propostas novas ({sum(p['kind'] == 'reply' for p in new)} respostas).")
    return len(new)


def send(gap_s=None):
    """Publica as respostas aprovadas; regista os comentários que o Afonso marcou como já publicados à mão."""
    st = _load(STATE, {"proposals": [], "history": []})
    ok = _load(OK_FILE, {})
    gap = int(gap_s if gap_s is not None else os.environ.get("ENGAGE_GAP_S") or "90")
    sent = 0
    changed = False
    # 10/12/2026 (Afonso): respostas nas nossas publicações 100% automáticas (ENGAGE_AUTO_REPLY=1, por omissão).
    # De hora a hora escreve a resposta aos comentários novos e publica-a sem esperar pelo painel; "Rejeitar" no painel
    # continua a travar uma resposta que ainda não saiu. ENGAGE_AUTO_REPLY=0 volta a exigir aprovação.
    auto = os.environ.get("ENGAGE_AUTO_REPLY", "1") == "1"
    if auto:
        new = replies(st)
        if new:
            st.setdefault("proposals", []).extend(new)
            changed = True
    for p in st.get("proposals", []):
        a = ok.get(p["id"]) or {}
        state = a.get("state") if isinstance(a, dict) else None
        if auto and p["kind"] == "reply" and not state and p.get("status") == "proposed":
            state = "ok"
        if p.get("status") in ("sent", "done", "rejected") or not state:
            continue
        text = check_text(a.get("text") or p["text"], max_words=10) or p["text"]
        if state == "no":
            p["status"] = "rejected"
            changed = True
        elif state == "done":
            p.update(status="done", text=text)
            st.setdefault("history", []).append(_hist(p, "manual"))
            changed = True
        elif state == "ok" and p["kind"] == "comment" and p.get("status") != "waiting":
            p.update(status="waiting", text=text)   # sem API para comentar em contas de outros: fica para o browser/à mão
            changed = True
        elif state == "ok" and p["kind"] == "reply" and ig_api.available(p["account"]):
            if sent >= 2:
                continue
            if sent:
                time.sleep(gap)
            try:
                rid = ig_api._req("POST", f"{p['comment_id']}/replies", p["account"], message=text).get("id")
                p.update(status="sent", text=text, sent_at=_now().isoformat()[:16], reply_id=rid)
                st.setdefault("history", []).append(_hist(p, "api"))
                sent += 1
            except ig_api.IGError as e:
                p.update(status="failed", error=str(e)[:200])
                print(f"Resposta a @{p.get('target')}: falhou ({e}).")
            changed = True
    if changed:
        st["history"] = st.get("history", [])[-400:]
        _save(STATE, st)
    if sent:
        print(f"Comentários: {sent} respostas publicadas.")
    return sent


def _hist(p, via):
    return {"at": _now().isoformat()[:16], "account": p["account"], "kind": p["kind"], "target": p.get("target"),
            "permalink": p.get("permalink"), "comment_id": p.get("comment_id"), "player": p.get("player", ""), "text": p["text"], "via": via}


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "scan"
    try:
        if cmd == "scan":
            scan(force="--force" in argv)
        elif cmd == "send":
            send()
        else:
            print("uso: python ig_engage.py scan [--force] | send")
            return 2
    except ig_api.IGError as e:
        print(f"Comentários: falhou ({e}).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
