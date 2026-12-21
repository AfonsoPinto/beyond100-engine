"""Natal 2026 — posts reais (ténis e padel) a partir de autorizadas/registo.json do repositório privado."""
import json, os, subprocess, sys
sys.path.insert(0, "/tmp/xmas")
import make2 as M
from PIL import Image

D = "/tmp/xmas/real"; os.makedirs(D, exist_ok=True)
REPO = "/home/claude/beyond100"
reg = json.loads(subprocess.run(["git", "-C", REPO, "show", "origin/main:autorizadas/registo.json"], capture_output=True, text=True).stdout)
lista = json.loads(subprocess.run(["git", "-C", REPO, "show", "origin/main:autorizadas/lista.json"], capture_output=True, text=True).stdout)


def photo_of(name, sport):
    rs = [r for r in reg if r.get("player") == name and (r.get("sport") or "tennis") == sport]
    if not rs:
        return None
    r = sorted(rs, key=lambda r: r.get("saved") or "")[-1]
    base = "padel/photos/autorizadas" if sport == "padel" else "photos/autorizadas"
    out = f"{D}/{r['file']}"
    if not os.path.exists(out):
        b = subprocess.run(["git", "-C", REPO, "show", f"origin/main:{base}/{r['file']}"], capture_output=True).stdout
        if not b:
            return None
        open(out, "wb").write(b)
    return out, r.get("credit") or ("Photo: " + r["handle"])


EXTRA = {"tennis": [], "padel": []}
TAG_ONLY = {"tennis": ["knoxchallenger"], "padel": []}          # marcados, sem bola no fecho (sem foto real)
CAP = {"tennis": ("Merry Christmas from Beyond100 🎄\n\nFrom the Challenger and WTA 125 courts to wherever you're spending the holidays: rest up, recharge and see you on court in 2027 🎾\n\n"
                  "Featuring some of the players whose seasons we loved following: {tags}\n\n"
                  "Follow @beyond100.tennis for the stories beyond the top 100.\n\n#tennis #ChallengerTour #WTA125 #MerryChristmas #Beyond100"),
       "padel": ("Merry Christmas from Beyond Padel 🎄\n\nFrom every court on the tour to wherever you're spending the holidays: rest up, recharge and see you on court in 2027 🎾\n\n"
                 "Featuring some of the players whose seasons we loved following: {tags}\n\n"
                 "Follow @beyond100.padel for every draw, not just the finals.\n\n#padel #PremierPadel #BeyondPadel #MerryChristmas")}
out = {}
for sport in ("tennis", "padel"):
    ppl = [e for e in lista if e["sport"] == sport]
    with_ph = [(e, photo_of(e["name"], sport)) for e in ppl]
    slides, tags = [], []
    M.cover(sport, f"{D}/{sport}-00.jpg"); slides.append(f"{D}/{sport}-00.jpg")
    ok = [(e, p) for e, p in with_ph if p]
    for n, (e, (ph, cr)) in enumerate(ok, 1):
        parts = e["name"].split(); first, last = parts[0], " ".join(parts[1:]) if len(parts) > 1 else parts[0]
        if e["name"] == "Jimena Velasco Postiguillo": last = "Velasco"
        if e["name"] == "Patricia Maria Ribeiro": last = "Ribeiro"
        fn = f"{D}/{sport}-{n:02d}.jpg"
        M.player(sport, ph, first, last, e["handle"], cr, n, len(ok), fn); slides.append(fn)
        tags.append([{"username": e["handle"].lstrip("@"), "x": 0.5, "y": 0.6}])
    people = [(e["handle"], e["name"], p[0]) for e, p in with_ph if p]       # 21/12: nada sem foto (sem iniciais)
    tag_people = [e["handle"] for e in ppl] + ["@" + u for u in TAG_ONLY[sport]]
    fn = f"{D}/{sport}-99.jpg"; M.closing(sport, people, fn); slides.append(fn)
    allh = [h.lstrip("@") for h in tag_people][:20]
    tags = [[{"username": u, "x": 0.1 + 0.8 * i / max(1, len(allh) - 1), "y": 0.9} for i, u in enumerate(allh)]] + tags + \
           [[{"username": u, "x": 0.5, "y": 0.5 + 0.03 * i} for i, u in enumerate(allh)]]
    out[sport] = {"slides": slides, "tags": tags, "caption": CAP[sport].format(tags=" ".join(h for h in tag_people if h != "@knoxchallenger") + ("\nSeason's greetings to @knoxchallenger and every tournament on the calendar." if sport == "tennis" else "")),
                  "sem_foto": [e["name"] for e, p in with_ph if not p]}
json.dump(out, open(f"{D}/plan.json", "w"), ensure_ascii=False, indent=1)
for sport in out:
    ims = [Image.open(s) for s in out[sport]["slides"]]; k = len(ims); cols = min(4, k); rows = (k + cols - 1) // cols
    sh = Image.new("RGB", (cols * 420 + 10, rows * 535 + 10), (240, 240, 240))
    for i, im in enumerate(ims): sh.paste(im.resize((405, 506)), (10 + (i % cols) * 420, 10 + (i // cols) * 535))
    sh.save(f"/home/claude/natal-{sport}-final.jpg", quality=90)
    print(sport, len(ims), "slides; sem foto:", out[sport]["sem_foto"])
