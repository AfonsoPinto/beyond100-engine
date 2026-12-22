"""Reels com os vídeos dos torneios que nos autorizaram (14/12/2026, decisões do Afonso; valem para todos os torneios).

  - Só durante o torneio e só para os nossos posts desse torneio: um resultado do quadro principal cujo vencedor aparece
    num vídeo que o torneio publicou no Instagram depois do jogo (legenda com o apelido do vencedor).
  - O vídeo tem prioridade sobre a foto: o post com foto desse jogo fica de fora (e o publicador segura durante TV_WAIT_H
    os posts com foto dos torneios autorizados, para dar tempo ao torneio de publicar o vídeo).
  - Leva sempre o nosso grafismo por cima (marca, torneio e ronda, crédito "Video: @torneio"; sem placar: o vídeo pode
    já o trazer), resultado e crédito na legenda
    e marcação do vencedor e do torneio.
  - Estes Reels podem passar o limite de 1 Reel e de 3 posts por dia (máximo TOTAL_MAX_POSTS = 5 publicações por dia na
    conta, com TV_GAP_H = 2 h entre publicações): ver reels.make.publish.
  - Só vídeos filmados pela equipa do torneio: legendas que falam de transmissões (Tennis TV, Challenger TV...) ficam de fora.

Torneios autorizados: autorizadas/torneios_autorizados.json (repositório de dados), escrito pelo Claude quando um torneio diz sim:
  [{"sport": "tennis", "handle": "@knoxchallenger", "match": "Knoxville", "since": "2026-12-13"}]
  "match": palavras que têm de aparecer todas no nome do torneio nos resultados.
Vídeos: API oficial do Instagram (business discovery; só contas profissionais), sem Claude e sem browser.

  python -m reels.tournament_video                 faz os Reels dos vídeos novos
  python -m reels.tournament_video test out.mp4    vídeo de teste (padrão de cores) para ver o grafismo"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import unicodedata

from PIL import Image, ImageDraw

from reels.rbcp_video import W, H, NAVY, DEEP, CREAM, VOLT, SOFT, SAFE_L, SAFE_R, f, fit, pill, dur

# 22/12/2026 (Afonso): cada modalidade com as suas cores (ténis verde, padel azul) e o endereço do site no cartão final
THEMES = {"tennis": ((14, 58, 45), (9, 40, 31), (176, 196, 183), "beyond100tennis.com"),
          "padel": (NAVY, DEEP, SOFT, "beyond100tennis.com/padel")}


def theme(sport):
    global NAVY, DEEP, SOFT, SITE
    NAVY, DEEP, SOFT, SITE = THEMES[sport]


def shade(im, y0, y1, a0, a1):
    """Sombra em degradê na cor da modalidade."""
    d = ImageDraw.Draw(im)
    for y in range(y0, y1):
        d.line([(0, y), (W, y)], fill=DEEP + (int(a0 + (a1 - a0) * (y - y0) / max(1, y1 - y0)),))


CAM = re.compile(r"(?:📷|📸|🎥|video(?:s)?\s*(?:by|:)|filmed\s*by|photo(?:s)?\s*(?:by|:))\s*@?([A-Za-z0-9._]{2,30})", re.I)
AUTH_FILE = os.path.join("autorizadas", "torneios_autorizados.json")
SEEN_FILE = os.path.join("autorizadas", "torneios_videos.json")      # vídeos já usados / jogos já tratados
MAX_AGE_H = float(os.environ.get("TV_MAX_AGE_H") or "30")            # jogos mais antigos que isto já não são notícia
BROADCAST = re.compile(r"tennis\s*tv|challenger\s*tv|125\s*live|itf\s*live|broadcast|transmiss|bein|eurosport|espn|tennis\s*channel", re.I)
ROUNDS = [(r"semi|1/2", 4, "SEMIFINAL"), (r"quarter|1/4", 3, "QUARTERFINAL"), (r"1/8|round of 16|r16", 2, "ROUND OF 16"),
          (r"1/16|round of 32|r32", 1, "ROUND OF 32"), (r"1/32|round of 64|r64|first round|1st round", 0, "FIRST ROUND"), (r"^\s*finals?\s*$", 5, "FINAL")]
theme("tennis")                                                      # este módulo só faz ténis; player_clip muda para padel
LAYER = {}                                                           # dados do jogo para os grafismos (ver render)


def _n(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def authorised(sport=None):
    return [t for t in _load(AUTH_FILE, []) if isinstance(t, dict) and t.get("handle") and t.get("match")
            and (sport is None or t.get("sport") == sport)]


def tournament_of(name, sport):
    """O torneio autorizado a que pertence este nome de torneio (dos resultados), ou None."""
    words = set(_n(name).split())
    for t in authorised(sport):
        if set(_n(t["match"]).split()) <= words:
            return t
    return None


def is_qual(r):
    return "qualif" in (r.get("round") or "").lower() or bool(r.get("q"))


def round_label(r):
    rd = (r.get("round") or "").lower()
    for k, rank, lab in ROUNDS:
        if re.search(k, rd):
            return rank, lab
    return 0, (r.get("round") or "").upper()


def surname(name):
    parts = _n(name).split()
    return parts[-1] if parts else ""


def videos(handle, sport):
    """Vídeos recentes da conta do torneio (business discovery)."""
    import ig_api
    acc = next((a for a in (sport, "tennis", "padel") if ig_api._tok(a)), None)
    if not acc:
        raise RuntimeError("sem token da API do Instagram")
    uid = ig_api.user_id(acc)
    fl = ("business_discovery.username(%s){media.limit(30){id,caption,media_type,media_product_type,media_url,permalink,timestamp}}"
          % handle.lstrip("@"))
    d = ig_api._req("GET", uid, acc, fields=fl)
    return [m for m in ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []
            if m.get("media_type") == "VIDEO" and m.get("media_url")]


def match_video(r, vids, used, either=False):
    """O vídeo do torneio deste jogo: publicado entre o dia do jogo e 2 dias depois, legenda com o apelido do vencedor,
    sem falar de transmissões. Se mais de um, o que também nomeia o adversário; depois o mais antigo (o do próprio jogo)."""
    w, l = r["p%d" % r["winner"]]["name"], r["p%d" % (3 - r["winner"])]["name"]
    sw, sl = surname(w), surname(l)
    try:
        d0 = dt.date.fromisoformat(r["date"])
    except (KeyError, ValueError):
        return None
    best = []
    for m in vids:
        if m.get("permalink") in used:
            continue
        cap = m.get("caption") or ""
        if BROADCAST.search(cap):
            continue
        try:
            day = dt.datetime.strptime(m.get("timestamp", ""), "%Y-%m-%dT%H:%M:%S%z").date()
        except ValueError:
            continue
        if not (d0 <= day <= d0 + dt.timedelta(days=2)):
            continue
        words = set(_n(cap).split())
        if not sw or sw not in words:
            if not (either and sl and sl in words):
                continue
        best.append((0 if sl in words else 1, m.get("timestamp"), m))
    best.sort(key=lambda x: (x[0], x[1]))
    return best[0][2] if best else None


def videographer(m):
    """Quem filmou, quando a legenda do torneio o credita (📷/📸/🎥 nome): leva crédito também."""
    x = CAM.search((m or {}).get("caption") or "")
    return ("@" + x.group(1).rstrip(".")) if x else ""


def sets_of(r):
    """games = [[sets do jogador 1], [sets do jogador 2]] -> ["6-3", "3-6", "7-6"] do lado do vencedor."""
    g = r.get("games") or [[], []]
    w = r["winner"]
    gw, gl = (list(g[w - 1]) if len(g) > 1 else []), (list(g[2 - w]) if len(g) > 1 else [])
    return [f"{a}-{b}" for a, b in zip(gw, gl)]


# ------------------------------------------------------------------ grafismo (mesmo modelo dos Reels do RBCP)
def brand_layer():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade(im, 0, 420, 150, 0)                                         # 14/12/2026 (Afonso): sem corte visível em cima
    d = ImageDraw.Draw(im)
    TY = 170                                                         # 14/12/2026 (Afonso: espaço a mais em cima): logo abaixo do cabeçalho "Reels" do Instagram
    x = pill(d, SAFE_L, TY, LAYER["brand"], CREAM, NAVY, 30)
    tag = f"{LAYER['tournament']} · {LAYER['round']}"
    tf = f("Inter-ExtraBold.otf", 30)
    while d.textlength(tag, font=tf) + 40 > SAFE_R - (x + 14) and tf.size > 20:
        tf = f("Inter-ExtraBold.otf", tf.size - 2)
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle([x + 14, TY, x + 14 + tw + 40, TY + 56], radius=28, outline=CREAM, width=3)
    d.text((x + 34 + tw / 2, TY + 28), tag, font=tf, fill=CREAM, anchor="mm")
    d.text((SAFE_L + 4, TY + 56 + 22), LAYER["credit_line"], font=fit(d, LAYER["credit_line"], "Inter-SemiBold.otf", 28, SAFE_R - SAFE_L), fill=CREAM, anchor="lt")
    return im


def end_layer():
    im = Image.new("RGBA", (W, H), DEEP + (235,))
    d = ImageDraw.Draw(im)
    d.text((W / 2, 820), LAYER["brand"], font=f("InterDisplay-Black.otf", 92), fill=CREAM, anchor="mm")
    d.text((W / 2, 930), LAYER["tagline"], font=f("Inter-SemiBold.otf", 40), fill=SOFT, anchor="mm")
    ft = f("Inter-ExtraBold.otf", 34)
    t = f"Follow {LAYER['account']}"
    pill(d, W / 2 - (d.textlength(t, font=ft) + 40) / 2, 1010, t, VOLT, NAVY, 34)
    fs = f("Inter-ExtraBold.otf", 40)
    d.text((W / 2, 1150), SITE, font=fs, fill=CREAM, anchor="mm")
    d.text((W / 2, 1204), "Results, players and rankings", font=f("Inter-SemiBold.otf", 30), fill=SOFT, anchor="mm")
    d.text((W / 2, 1330), LAYER["credit_line"], font=f("Inter-SemiBold.otf", 30), fill=SOFT, anchor="mm")
    return im


def render(src, dst):
    """14/12/2026 (Afonso): sem placar por cima: o vídeo do torneio pode já trazer o resultado. Só a marca, o torneio e a
    ronda, o crédito e o cartão final; o resultado vai na legenda."""
    os.makedirs("_reel", exist_ok=True)
    brand_layer().save("_reel/tv_brand.png")
    end_layer().save("_reel/tv_end.png")
    T = dur(src)
    e0 = max(0.0, T - 3.0)
    # formato do Reel: 1080x1920 (9:16). Vídeo vertical: enche o ecrã. Vídeo horizontal, quadrado ou 4:5 (cortar tiraria a
    # jogada dos lados): fica inteiro ao centro, com o próprio vídeo desfocado a encher o fundo.
    try:
        sw, sh = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                          "-of", "csv=p=0:s=x", src], capture_output=True, text=True).stdout.strip().split("x")[:2])
    except ValueError:
        sw, sh = W, H
    if sw / max(sh, 1) <= 0.62:
        base = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[v0];"
    else:
        base = (f"[0:v]split[a][b];[a]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
                f"boxblur=10:2,scale={W}:{H},eq=brightness=-0.12[bg];[b]scale={W}:-2,setsar=1[fg];"
                f"[bg][fg]overlay=0:(H-h)/2,setsar=1[v0];")
    fc = (base +
          f"[v0][1:v]overlay=0:0:enable='lt(t,{e0})'[v1];"
          f"[2:v]format=rgba,fade=t=in:st={e0}:d=0.4:alpha=1[e];[v1][e]overlay=0:0:enable='gte(t,{e0})'[v]")
    kbps = int(min(6500, max(2500, 22e6 * 8 / max(T, 1) / 1000 - 192)))
    tmp = dst + ".part.mp4"
    inputs = ["-i", src,
              "-loop", "1", "-t", str(T), "-i", "_reel/tv_brand.png",
              "-loop", "1", "-t", str(T), "-i", "_reel/tv_end.png"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-map", "0:a?",
                    "-c:v", "libx264", "-preset", os.environ.get("TV_PRESET", "medium"), "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{kbps * 2}k", "-t", str(T),
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, dst)
    return T


def caption(r, t, winner_handle, label, cam=""):
    w, l = r["p%d" % r["winner"]]["name"], r["p%d" % (3 - r["winner"])]["name"]
    who = f"{w} ({winner_handle})" if winner_handle else w
    tn = r.get("tournament") or t["match"]
    head = f"{who} wins the {tn} title 🏆" if label == "FINAL" else f"{who} beats {l} at {tn}"
    return "\n".join([head, f"{label.title()} · {' '.join(sets_of(r))}", f"🎥 Video: {t['handle']}" + (f" · {cam}" if cam and cam.lower() != t["handle"].lower() else ""),
                      "Follow @beyond100.tennis for the stories beyond the top 100.", "",
                      "#tennis #ATPChallenger #WTA #beyond100"])


def _layer_for(r, t, cam=""):
    rank, lab = round_label(r)
    try:
        date = dt.date.fromisoformat(r["date"]).strftime("%d %b %Y").upper()
    except (KeyError, ValueError):
        date = ""
    LAYER.clear()
    LAYER.update(brand="BEYOND100", tagline="The stories beyond the top 100", account="@beyond100.tennis",
                 tournament=(r.get("tournament") or t["match"]).upper(), round=lab, label=lab, credit=t["handle"],
                 w=r["p%d" % r["winner"]]["name"], l=r["p%d" % (3 - r["winner"])]["name"], sets=sets_of(r), date=date,
                 credit_line=f"Video: {t['handle']}" + (f" · {cam}" if cam and cam.lower() != t["handle"].lower() else ""))
    return rank, lab


def _skip_photo_post(rid):
    """O vídeo tem prioridade: o post com foto deste jogo (se ainda na fila) fica de fora."""
    try:
        posts = json.load(open("posts.json", encoding="utf-8"))
    except (OSError, ValueError):
        return False
    hit = False
    for es in posts.values():
        for e in es:
            if str(e.get("id")) == str(rid):
                if e.get("sent") and not e.get("skipped"):
                    return None                                     # a foto já saiu: não repetimos o jogo
                if not e.get("sent"):
                    e["sent"], e["skipped"], hit = True, "vídeo do torneio", True
    if hit:
        json.dump(posts, open("posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return hit


def make():
    if not authorised("tennis"):
        return
    from reels import make as rm
    from result_card import load_results
    import requests
    now = dt.datetime.now(dt.timezone.utc)
    seen = _load(SEEN_FILE, {"used": [], "done": []})
    st = rm.load()
    cut = (now - dt.timedelta(hours=MAX_AGE_H + 24)).date().isoformat()
    cands = []
    for r in load_results():
        if r.get("winner") not in (1, 2) or is_qual(r) or (r.get("date") or "") < cut or str(r.get("id")) in seen["done"]:
            continue
        t = tournament_of(r.get("tournament"), "tennis")
        if t:
            cands.append((round_label(r)[0], r, t))
    if not cands:
        return
    cands.sort(key=lambda x: -x[0])                                  # finais primeiro
    cache = {}
    made = 0
    for rank, r, t in cands:
        if made >= int(os.environ.get("TV_MAX_RENDER") or "2"):
            break
        h = t["handle"]
        if h not in cache:
            try:
                cache[h] = videos(h, "tennis")
            except Exception as e:
                print(f"Vídeos de {h}: falhou ({type(e).__name__}: {str(e)[:120]})")
                cache[h] = []
        m = match_video(r, cache[h], set(seen["used"]))
        if not m and rank >= 4:                                       # 14/12/2026 (Afonso): meias e finais sem vídeo do vencedor -> vídeo do derrotado
            m = match_video(r, cache[h], set(seen["used"]), either=True)
        if not m:
            continue
        rid = f"tv-{r['id']}"
        if any(i["id"] == rid for i in st["items"]):
            seen["done"].append(str(r["id"])); continue
        prev = _skip_photo_post(r["id"])
        if prev is None:
            print(f"Vídeo do torneio {r['id']}: a foto deste jogo já saiu, não repete.")
            seen["done"].append(str(r["id"])); continue
        if not rm.ffmpeg_ok():
            print("Vídeo do torneio: ffmpeg indisponível, fica para a próxima."); return
        cam = videographer(m)
        _, lab = _layer_for(r, t, cam)
        os.makedirs(rm.DIR, exist_ok=True)
        src, dst = os.path.join("_reel", "tv_src.mp4"), os.path.join(rm.DIR, rid + ".mp4")
        os.makedirs("_reel", exist_ok=True)
        try:
            resp = requests.get(m["media_url"], timeout=300)
            if resp.status_code != 200:
                raise ValueError(f"HTTP {resp.status_code}")
            open(src, "wb").write(resp.content)
            T = render(src, dst)
        except Exception as e:
            print(f"Vídeo do torneio {r['id']}: falhou ({type(e).__name__}: {str(e)[:100]})")
            continue
        finally:
            try: os.remove(src)
            except OSError: pass
        try:
            import result_card
            wh = result_card.handle_of(r["p%d" % r["winner"]]["name"])
        except Exception:
            wh = None
        item = dict(id=rid, kind="tvideo", sport="tennis", gender=r.get("gender") or "men", tournament=r.get("tournament"),
                    champ=r["p%d" % r["winner"]]["name"], file=os.path.basename(dst), due=rm.iso(rm.now()), made=rm.iso(rm.now()),
                    caption=caption(r, t, wh, lab, cam)[:2200], posted=None, v=rm.VERSION, result=str(r["id"]), source=m.get("permalink"),
                    tags=[x.lstrip("@") for x in (wh, h, cam) if x], rank=rank)
        st["items"].append(item)
        st["done"].append(rid)
        seen["used"].append(m.get("permalink"))
        seen["done"].append(str(r["id"]))
        made += 1
        print(f"Vídeo do torneio: Reel {rid} feito ({r.get('tournament')}, {lab}, {T:.0f}s; vídeo {m.get('permalink')}).")
    json.dump(st, open(rm.STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs(os.path.dirname(SEEN_FILE), exist_ok=True)
    seen["used"], seen["done"] = seen["used"][-400:], seen["done"][-2000:]
    json.dump(seen, open(SEEN_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def test(dst, src=None):
    r = {"id": 219229, "date": "2026-11-13", "tournament": "Knoxville", "round": "1/8-finals", "winner": 1,     # jogo real do arquivo
         "p1": {"name": "Abedallah Shelbayh"}, "p2": {"name": "Marcos Giron"}, "games": [[6, 3, 7], [3, 6, 6]]}
    _layer_for(r, {"handle": "@knoxchallenger", "match": "Knoxville"})
    os.makedirs("_reel", exist_ok=True)
    if not src:
        src = "_reel/tv_test.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=12",
                        "-f", "lavfi", "-i", "sine=f=220:d=12", "-shortest", "-pix_fmt", "yuv420p", src], check=True)
    os.environ.setdefault("TV_PRESET", "veryfast")
    render(src, dst)
    print(caption(r, {"handle": "@knoxchallenger", "match": "Knoxville"}, "@abdullahshelbayhh", round_label(r)[1]))


def real(dst):
    """Exemplo com um vídeo verdadeiro de um torneio autorizado (para o Afonso aprovar): procura no arquivo os jogos do
    torneio, sem limite de idade, e usa o primeiro vídeo publicado pelo torneio que bata com um deles."""
    t = authorised("tennis")[0]
    arc = _load("archive.json", []) or __import__("result_card").load_results()
    rs = [r for r in arc if r.get("winner") in (1, 2) and not is_qual(r) and tournament_of(r.get("tournament"), "tennis")]
    rs.sort(key=lambda r: (-round_label(r)[0], r.get("date") or ""))
    vids = videos(t["handle"], "tennis")
    print(f"{t['handle']}: {len(vids)} vídeos; {len(rs)} jogos do quadro principal no arquivo")
    for r in rs:
        m = match_video(r, vids, set()) or match_video(r, vids, set(), either=True)
        if not m:
            continue
        cam = videographer(m)
        _, lab = _layer_for(r, t, cam)
        import requests
        os.makedirs("_reel", exist_ok=True)
        src = os.path.join("_reel", "tv_src.mp4")
        open(src, "wb").write(requests.get(m["media_url"], timeout=300).content)
        render(src, dst)
        try:
            import result_card
            wh = result_card.handle_of(r["p%d" % r["winner"]]["name"])
        except Exception:
            wh = None
        open(dst + ".txt", "w", encoding="utf-8").write(caption(r, t, wh, lab, cam) + "\n\nVídeo original: " + (m.get("permalink") or "") + "\n")
        print(f"Exemplo feito: jogo {r['id']} ({lab}, {r['date']})")
        return True
    print("Nenhum vídeo do torneio bate com um jogo do arquivo (legenda sem o apelido do vencedor ou fora de datas).")
    for m in vids:                                                   # diagnóstico (só data e início da legenda, conteúdo público)
        print("-", (m.get("timestamp") or "")[:10], m.get("media_product_type"), "|", re.sub(r"\s+", " ", (m.get("caption") or ""))[:110])
    return False


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "real":
        sys.exit(0 if real(sys.argv[2]) else 1)
    if len(sys.argv) > 2 and sys.argv[1] == "test":
        test(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        make()
