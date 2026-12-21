"""Highlights semanais de padel com os News Cuts do Red Bull Content Pool (15/12/2026: o Afonso confirmou que a licença
do RBCP cobre a edição; desenho aprovado a 15/12 11:05, o mesmo dos Reels dos torneios).

Regra "AI Prohibition" do RBCP: nada do que é descarregado passa pela IA. Os momentos são escolhidos por código, nunca por
alguém ou alguma IA a ver o vídeo. Corre só no GitHub.
21/12/2026 (Afonso: o de 21/12 quase não mostrava jogadas): em vez de pontos fixos (20/50/80%), o código mede o som do
vídeo (volume a cada 0,25 s) e escolhe os momentos em que o público explode — isso acontece no fim de um ponto — e
mostra os segundos ANTES desse pico (a jogada) e o início da reação. Evita o princípio e o fim do vídeo (títulos,
entrevistas).
21/12/2026 11h23 (Afonso: "cortes secos, demasiado rápidos"): 3 momentos de 9 s, com fade de 0,4 s (imagem e som) na
entrada e saída de cada um, em vez de 4 cortes secos de 6 s.

Estrutura: abertura "WEEK IN PADEL" (2,5 s) → 3 momentos de 9 s (com fades) com "BEYOND PADEL · <torneio> · <ronda>", "n/3" e o
crédito "© Red Bull Media House" → cartão final "Follow".

  python -m reels.padel_highlights test <saída.mp4> <vídeo1> [<vídeo2> ...]   (exemplo para o Afonso ver)
"""
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw

from reels.rbcp_video import W, H, NAVY, DEEP, CREAM, VOLT, SOFT, SAFE_L, SAFE_R, CREDIT, f, pill, shade, dur

CLIP_S = float(os.environ.get("HL_CLIP_S") or "9")
N_MOMENTS = int(os.environ.get("HL_MOMENTS") or "4")
FADE = 0.4
POINTS = (0.2, 0.4, 0.6, 0.8)                                    # só se o vídeo não tiver som
STEP = 0.25                                                      # segundos por medição de volume
AFTER = 2.0                                                      # segundos de reação depois do pico


def _loudness(src):
    """Volume (dB RMS) a cada STEP segundos, medido pelo ffmpeg. Lista vazia se não houver som."""
    sr = 8000
    af = f"aresample={sr},asetnsamples={int(sr * STEP)},astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-af", af, "-f", "null", "-"], capture_output=True, text=True)
    out = []
    for ln in r.stdout.splitlines():
        if "RMS_level=" in ln:
            v = ln.split("=", 1)[1].strip()
            try:
                out.append(max(-90.0, float(v)))
            except ValueError:
                out.append(-90.0)
    return out


def moments(src, n, T=None):
    """Inícios dos n melhores trechos de CLIP_S s: picos de som (público a reagir ao fim do ponto), com a jogada antes.
    Picos = subida forte do volume face aos 2 s anteriores; sem sobreposição; fora dos primeiros/últimos 8%."""
    T = T or dur(src)
    lv = _loudness(src)
    if len(lv) < 20:
        return [max(0.0, min(T - CLIP_S - 0.1, T * p)) for p in POINTS[:n]]
    k = int(1 / STEP)                                            # janela de 1 s
    sm = [sum(lv[max(0, i - k // 2): i + k // 2 + 1]) / len(lv[max(0, i - k // 2): i + k // 2 + 1]) for i in range(len(lv))]
    back = int(2 / STEP)
    lo, hi = T * 0.08, T * 0.92
    cand = []
    for i in range(back, len(sm)):
        t = i * STEP
        st = t - (CLIP_S - AFTER)
        if st < lo or st + CLIP_S > hi:
            continue
        rise = sm[i] - min(sm[i - back:i])
        cand.append((rise * 1.0 + (sm[i] + 90) * 0.15, st))
    cand.sort(reverse=True)
    picks = []
    for sc, st in cand:
        if all(abs(st - p) >= CLIP_S + 1 for p in picks):
            picks.append(st)
        if len(picks) == n:
            break
    if len(picks) < n:                                           # vídeo curto: completa com pontos fixos
        for p in POINTS:
            st = max(0.0, min(T - CLIP_S - 0.1, T * p))
            if len(picks) < n and all(abs(st - q) >= CLIP_S for q in picks):
                picks.append(st)
    return sorted(picks)


def intro(title, sub1, sub2):
    im = Image.new("RGBA", (W, H), DEEP + (255,))
    d = ImageDraw.Draw(im)
    cx = (SAFE_L + SAFE_R) / 2
    tf = f("Inter-ExtraBold.otf", 30)
    t = "BEYOND PADEL"
    pill(d, cx - (d.textlength(t, font=tf) + 40) / 2, 640, t, CREAM, NAVY, 30)
    d.text((cx, 800), "WEEK IN", font=f("InterDisplay-Black.otf", 120), fill=CREAM, anchor="mm")
    d.text((cx, 940), title, font=f("InterDisplay-Black.otf", 160), fill=VOLT, anchor="mm")
    d.text((cx, 1080), sub1, font=f("Inter-SemiBold.otf", 40), fill=SOFT, anchor="mm")
    d.text((cx, 1135), sub2, font=f("Inter-SemiBold.otf", 40), fill=SOFT, anchor="mm")
    d.text((cx, 1300), CREDIT, font=f("Inter-SemiBold.otf", 28), fill=SOFT, anchor="mm")
    return im


def label(i, n, text):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade(im, 0, 460, 170, 0)
    d = ImageDraw.Draw(im)
    TY = 170
    x = pill(d, SAFE_L, TY, "BEYOND PADEL", CREAM, NAVY, 30)
    tf = f("Inter-ExtraBold.otf", 30)
    while d.textlength(text, font=tf) + 40 > SAFE_R - (x + 14) and tf.size > 20:
        tf = f("Inter-ExtraBold.otf", tf.size - 2)
    tw = d.textlength(text, font=tf)
    d.rounded_rectangle([x + 14, TY, x + 14 + tw + 40, TY + 56], radius=28, outline=CREAM, width=3)
    d.text((x + 34 + tw / 2, TY + 28), text, font=tf, fill=CREAM, anchor="mm")
    y2 = TY + 56 + 18
    d.rounded_rectangle([SAFE_L, y2, SAFE_L + 96, y2 + 46], radius=23, fill=VOLT)
    d.text((SAFE_L + 48, y2 + 23), f"{i}/{n}", font=f("Inter-ExtraBold.otf", 26), fill=NAVY, anchor="mm")
    d.text((SAFE_L + 112, y2 + 23), CREDIT, font=f("Inter-SemiBold.otf", 28), fill=CREAM, anchor="lm")
    return im


def end():
    im = Image.new("RGBA", (W, H), DEEP + (255,))
    d = ImageDraw.Draw(im)
    cx = (SAFE_L + SAFE_R) / 2
    d.text((cx, 820), "BEYOND PADEL", font=f("InterDisplay-Black.otf", 88), fill=CREAM, anchor="mm")
    d.text((cx, 925), "Every draw, not just the finals", font=f("Inter-SemiBold.otf", 38), fill=SOFT, anchor="mm")
    tf = f("Inter-ExtraBold.otf", 34)
    t = "Follow @beyond100.padel"
    pill(d, cx - (d.textlength(t, font=tf) + 40) / 2, 1000, t, VOLT, NAVY, 34)
    d.text((cx, 1220), CREDIT, font=f("Inter-SemiBold.otf", 30), fill=SOFT, anchor="mm")
    return im


def _run(a):
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + a, check=True)


ENC = ["-c:v", "libx264", "-preset", os.environ.get("HL_PRESET", "medium"), "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def _still(png, secs, out):
    _run(["-loop", "1", "-t", str(secs), "-i", png, "-f", "lavfi", "-t", str(secs), "-i", "anullsrc=r=48000:cl=stereo",
          "-vf", "fps=30,format=yuv420p", "-shortest", *ENC, out])


def _segment(src, start, png, out, d=None):
    """Trecho de CLIP_S segundos a partir de `start`, no formato 9:16 (vídeo horizontal: inteiro ao centro com o próprio
    vídeo desfocado por trás), com o grafismo por cima."""
    try:
        sw, sh = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                          "-of", "csv=p=0:s=x", src], capture_output=True, text=True).stdout.strip().split("x")[:2])
    except ValueError:
        sw, sh = W, H
    if sw / max(sh, 1) <= 0.62:
        base = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[v0];"
    else:
        base = (f"[0:v]split[a][b];[a]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
                f"boxblur=10:2,scale={W}:{H},eq=brightness=-0.12[bg];[b]scale={W}:-2,setsar=1[fg];[bg][fg]overlay=0:(H-h)/2,setsar=1[v0];")
    has_audio = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", src],
                                    capture_output=True, text=True).stdout.strip())
    d = d or CLIP_S
    inputs = ["-ss", f"{start:.2f}", "-t", f"{d:.2f}", "-i", src, "-loop", "1", "-t", f"{d:.2f}", "-i", png]
    fo = d - FADE
    fc = base + f"[v0][1:v]overlay=0:0,fade=t=in:st=0:d={FADE},fade=t=out:st={fo}:d={FADE},format=yuv420p[v]"
    amap = ["-map", "[a]"] if has_audio else []
    if has_audio:
        fc += f";[0:a]afade=t=in:st=0:d={FADE},afade=t=out:st={fo}:d={FADE}[a]"
    if not has_audio:
        inputs += ["-f", "lavfi", "-t", f"{d:.2f}", "-i", "anullsrc=r=48000:cl=stereo"]
        amap = ["-map", "2:a"]
    _run([*inputs, "-filter_complex", fc, "-map", "[v]", *amap, "-t", f"{d:.2f}", *ENC, out])


def build(sources, labels, out, title="PADEL", sub1="Premier Padel", sub2="", tmp="_hl"):
    """sources: vídeos (News Cuts). N_MOMENTS momentos ao todo, repartidos pelos vídeos, escolhidos pelo som (moments)."""
    os.makedirs(tmp, exist_ok=True)
    per = {}
    for k in range(N_MOMENTS):
        per[k % len(sources)] = per.get(k % len(sources), 0) + 1
    picks = []
    for j, cnt in per.items():
        got = []
        try:                                                     # 21/12/2026: o método do "Top 3 points" (campo à vista, troca de
            from reels import rbcp_top3                          # bolas, nunca atravessa um corte de plano) → pontos completos
            got = [(st, en - st) for st, en, _ in rbcp_top3.pick(sources[j], n=cnt, clip=10.0, tail=2.0)]
        except Exception as ex:
            print("Highlights: método dos pontos falhou,", type(ex).__name__)
        if not got:
            got = [(st, CLIP_S) for st in moments(sources[j], cnt)]
        print(f"Highlights: vídeo {j + 1}, momentos", [(round(a, 1), round(b, 1)) for a, b in got])
        picks += [(sources[j], st, dd, labels[j % len(labels)]) for st, dd in sorted(got)]
    intro(title, sub1, sub2).save(f"{tmp}/intro.png")
    end().save(f"{tmp}/end.png")
    parts = [f"{tmp}/p0.mp4"]
    _still(f"{tmp}/intro.png", 2.5, parts[0])
    for i, (src, st, dd, lab) in enumerate(picks, 1):
        label(i, len(picks), lab).save(f"{tmp}/l{i}.png")
        parts.append(f"{tmp}/p{i}.mp4")
        _segment(src, st, f"{tmp}/l{i}.png", parts[-1], dd)
    parts.append(f"{tmp}/p9.mp4")
    _still(f"{tmp}/end.png", 3, parts[-1])
    with open(f"{tmp}/list.txt", "w") as fh:
        fh.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    tmp_out = out + ".part.mp4"
    _run(["-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-c", "copy", "-movflags", "+faststart", tmp_out])
    os.replace(tmp_out, out)
    return out


def make():
    """Às segundas (Lisboa), um Reel com os momentos da semana anterior: News Cuts do RBCP descarregados nos últimos 7 dias
    (licença NEWS). Um por semana; conta para o limite de 1 Reel por dia (kind "highlights")."""
    import datetime as dt
    import json
    import requests
    from zoneinfo import ZoneInfo
    from reels import make as rm
    # 21/12/2026 (Afonso): EM PAUSA. Os resumos do RBCP misturam jogadas, entrevistas e festejos; volta quando houver
    # vídeos de pontos (tarefa do Content Pool). Ligar com HL_ENABLED=1.
    if os.environ.get("HL_ENABLED", "0").strip() != "1":
        return
    now = dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    if now.weekday() != 0 and os.environ.get("HL_FORCE") != "1":
        return
    wk = now.strftime("%G-W%V")
    rid = f"hl-{wk}"
    st = rm.load()
    if rid in st["done"]:
        return
    try:
        inbox = json.load(open(os.path.join("rbcp", "video_inbox.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return
    cut = (now.date() - dt.timedelta(days=6)).isoformat()
    # 21/12/2026 (Afonso: ecrã "B-ROLL" e cortes secos no fim): o "Newscut" horizontal é um pacote de notícias (peça
    # editada + imagens em bruto "B-roll" com cartão). Só o "Social Newscut Clean" (vertical, já montado) entra aqui.
    # 21/12/2026 (Afonso): fonte = os resumos diários verticais ("Daily Video 9:16" / "<torneio> - Day N - 9x16"), com
    # muito mais jogo; os pontos são escolhidos pelo método do "Top 3 points".
    def _daily(t):
        t = (t or "").lower()
        return ("daily video" in t and "9:16" in t) or (" day " in f" {t} " and "9x16" in t)
    vids = [e for e in inbox if e.get("url") and (e.get("downloaded") or "") >= cut and _daily(e.get("title"))]
    vids.sort(key=lambda e: e.get("title") or "")
    if not vids:
        return
    if not rm.ffmpeg_ok():
        return
    events = []
    for e in vids:
        ev = re.sub(r"^Premier Padel \d{4}\s*", "", e.get("event") or "").strip()
        if ev and ev not in events:
            events.append(ev)
    os.makedirs("_hl", exist_ok=True)
    srcs = []
    try:
        for i, e in enumerate(vids[-3:]):                      # os 3 dias mais recentes (meias e final)
            pth = f"_hl/src{i}.mp4"
            r = requests.get(e["url"], timeout=600)
            if r.status_code != 200:
                continue
            open(pth, "wb").write(r.content)
            srcs.append(pth)
        if not srcs:
            return
        a, b = now.date() - dt.timedelta(days=7), now.date() - dt.timedelta(days=1)
        span = f"{a.day}–{b.day} {b.strftime('%B')}" if a.month == b.month else f"{a.day} {a.strftime('%b')} – {b.day} {b.strftime('%b')}"
        lab = [f"{ev.upper()}" for ev in events] or ["PREMIER PADEL"]
        os.makedirs(rm.DIR, exist_ok=True)
        dst = os.path.join(rm.DIR, rid + ".mp4")
        build(srcs, lab, dst, sub1=f"Premier Padel · {span}", sub2=" · ".join(events)[:40] + f": {N_MOMENTS} moments" if events else f"{N_MOMENTS} moments")
    finally:
        for p_ in srcs:
            try: os.remove(p_)
            except OSError: pass
    cap = "\n".join([f"Week in padel 🎾 {' · '.join(events)}" if events else "Week in padel 🎾",
                     f"{N_MOMENTS} moments from the week on the Premier Padel tour.", "🎥 © Red Bull Media House", "",
                     "Follow @beyond100.padel for every draw, not just the finals.", "",
                     "#padel #premierpadel #beyondpadel"])
    st["items"].append(dict(id=rid, kind="highlights", sport="padel", gender="men", file=os.path.basename(dst),
                            due=rm.iso(rm.now()), made=rm.iso(rm.now()), caption=cap, posted=None, v=rm.VERSION,
                            tags=["premierpadel", "redbull"]))
    st["done"].append(rid)
    json.dump(st, open(rm.STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Highlights de padel: Reel {rid} feito ({len(srcs)} vídeos).")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        make()
    elif len(sys.argv) > 3 and sys.argv[1] == "test":
        build(sys.argv[3:], ["BARCELONA FINALS · FINALS WEEK"], sys.argv[2], sub1="Premier Padel · 9–14 December",
              sub2=f"Barcelona Finals: {N_MOMENTS} moments")
