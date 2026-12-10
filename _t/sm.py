import re, urllib.request, collections
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "beyond100-audit"}), timeout=60).read().decode()
root = get("https://beyond100tennis.com/sitemap.xml")
subs = re.findall(r"<loc>([^<]+\.xml)</loc>", root) or ["https://beyond100tennis.com/sitemap.xml"]
c = collections.Counter(); tot = 0
for s in subs:
    t = get(s) if s.endswith(".xml") and s != "https://beyond100tennis.com/sitemap.xml" else root
    for u in re.findall(r"<loc>([^<]+)</loc>", t):
        if u.endswith(".xml"): continue
        p = u.replace("https://beyond100tennis.com", "").strip("/").split("/")
        key = "/".join(p[:2]) if p[0] == "padel" and len(p) > 2 else (p[0] or "home")
        c[key] += 1; tot += 1
print("sitemaps", len(subs), "urls", tot)
for k, v in c.most_common(25): print(f"  {k}: {v}")
