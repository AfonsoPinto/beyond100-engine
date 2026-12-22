"""Reel com um vídeo que um jogador autorizado publicou (22/12/2026, Afonso: só vídeos recentes e que façam sentido).
O vídeo fica inteiro e com o som original; por cima só a nossa marca, o crédito e, nos primeiros segundos, o nome do jogador.
No fim, 2 s de cartão "Follow" (acrescentado, não tapa o vídeo).
  render(src, dst, sport, name, handle, tag, sub)"""
import os
import subprocess

from PIL import Image, ImageDraw

from reels import tournament_video as tv
from reels.rbcp_video import W, H, CREAM, VOLT, SAFE_L, SAFE_R, f, fit, dur

BRAND = {"tennis": ("BEYOND100", "The stories beyond the top 100", "@beyond100.tennis"),
         "padel": ("BEYOND PADEL", "Padel beyond the big names", "@beyond100.padel")}


def name_layer(name, sub):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(1120, 1720):                                      # sombra que nasce e morre suave (sem corte visível)
        k = 1 - abs(y - 1410) / 300
        d.line([(0, y), (W, y)], fill=tv.DEEP + (int(175 * max(0, k) ** 1.3),))
    d.rectangle([SAFE_L, 1330, SAFE_L + 10, 1482], fill=VOLT)
    d.text((SAFE_L + 34, 1322), name, font=fit(d, name, "InterDisplay-Black.otf", 74, SAFE_R - SAFE_L - 40), fill=CREAM, anchor="lt")
    d.text((SAFE_L + 34, 1424), sub, font=fit(d, sub, "Inter-SemiBold.otf", 38, SAFE_R - SAFE_L - 40), fill=CREAM, anchor="lt")
    return im


def beat(path, secs, bpm=104):
    """Batida nossa, gerada por código (sem direitos), para vídeos que trazem música de terceiros."""
    from reels.sound import Mix
    m = Mix(secs); m.pad(0, secs); m.beat(0, secs, bpm=bpm); m.write(path, secs)


def render(src, dst, sport, name, handle, tag, sub, end=2.0, own_sound=False):
    """own_sound: troca o som do vídeo pela nossa batida (o original traz música com direitos)."""
    brand, line, acc = BRAND[sport]
    tv.theme(sport)
    tv.LAYER.clear()
    tv.LAYER.update(brand=brand, tagline=line, account=acc, tournament=name.upper(), round=tag, credit_line=f"Video: {handle}")
    os.makedirs("_reel", exist_ok=True)
    tv.brand_layer().save("_reel/pc_brand.png"); name_layer(name, sub).save("_reel/pc_name.png")
    bg = Image.new("RGBA", (W, H), tv.DEEP + (255,)); bg.alpha_composite(tv.end_layer()); bg.convert("RGB").save("_reel/pc_end.png")
    T = dur(src)
    snd = []
    if own_sound:
        beat("_reel/pc_beat.wav", T); snd = ["-t", f"{T}", "-i", "_reel/pc_beat.wav"]
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,fps=30,format=yuv420p[b];"
          f"[2:v]format=rgba,fade=t=in:st=0.3:d=0.3:alpha=1,fade=t=out:st=4.2:d=0.4:alpha=1[n];"
          f"[b][1:v]overlay=0:0[x];[x][n]overlay=0:0:enable='lt(t,4.7)'[v0];"
          f"[3:v]fps=30,setsar=1,format=yuv420p[e];[v0][e]xfade=transition=fade:duration=0.4:offset={T - 0.4:.3f},format=yuv420p[v];"
          f"[{4 if own_sound else 0}:a]afade=t=out:st={T - 0.8:.3f}:d=0.8,apad=pad_dur={end:.2f}[a]")
    total = T - 0.4 + end
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-loop", "1", "-t", f"{T}", "-i", "_reel/pc_brand.png", "-loop", "1", "-t", "5", "-i", "_reel/pc_name.png",
                    "-loop", "1", "-t", f"{end}", "-i", "_reel/pc_end.png", *snd, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", dst], check=True)
    return total
