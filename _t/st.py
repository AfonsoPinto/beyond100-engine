import json, os, re, sys
sys.path.insert(0, ".")
import ig_api, ig_weekly
def cont(acc, label, **p):
    try:
        cid = ig_api._req("POST", f"{ig_api.user_id(acc)}/media", acc, media_type="STORIES", **p)["id"]
        ig_api._wait(acc, cid, minutes=8)
        print(label, "-> contentor aceite (não publicado)")
    except Exception as e:
        print(label, "-> recusado:", e)
cont("padel", "padel imagem + marcação", image_url="https://beyond100tennis.com/posts/story-results-2026-12-02.jpg",
     user_tags=json.dumps([{"username": "beyond100.tennis", "x": 0.5, "y": 0.3}]))
cont("padel", "padel vídeo do Reel + @redbull @premierpadel", video_url="https://beyond100tennis.com/reels/p-751-women-bracket.mp4",
     user_tags=json.dumps([{"username": u, "x": 0.5, "y": 0.88} for u in ("redbull", "premierpadel")]))
pl = json.load(open("_data/padel/data/players.json"))
names = {p["name"]: p.get("short_name") or p["name"].split()[-1] for p in pl.values() if isinstance(p, dict) and p.get("name")}
f = ig_weekly.handles_from("padel", "premierpadel", names, re.compile(r"padel|premier|fip|world|redbull|qatar", re.I))
print("perfis padel encontrados:", len(f))
for k, v in sorted(f.items()): print("  ", k, v)
