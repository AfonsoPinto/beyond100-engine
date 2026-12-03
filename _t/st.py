import re, sys, collections
sys.path.insert(0, ".")
import ig_api
for src in ("premierpadel", "fippadel", "padelfip"):
    try:
        d = ig_api._req("GET", ig_api.user_id("padel"), "padel", fields=f"business_discovery.username({src}){{media.limit(80){{caption}}}}")
        caps = [m.get("caption") or "" for m in ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []]
        c = collections.Counter(h for x in caps for h in set(re.findall(r"@([A-Za-z0-9._]{2,30})", x)))
        print(src, len(caps), "legendas;", len(c), "@ diferentes:", " ".join(f"{h}({n})" for h, n in c.most_common(40)))
        print("  exemplo:", (caps[0] if caps else "")[:200].replace("\n", " "))
    except Exception as e:
        print(src, "falhou:", e)
