import json, sys; sys.path.insert(0, "."); import ig_api
img = "https://beyond100tennis.com/posts/story-results-2026-12-02.jpg"
uid = ig_api.user_id("tennis")
for label, tags in [("com x,y", [{"username": "beyond100.padel", "x": 0.5, "y": 0.5}]), ("sem x,y", [{"username": "beyond100.padel"}])]:
    try:
        cid = ig_api._req("POST", f"{uid}/media", "tennis", media_type="STORIES", image_url=img, user_tags=json.dumps(tags))["id"]
        ig_api._wait("tennis", cid)
        print(label, "-> contentor aceite (não publicado)")
    except Exception as e:
        print(label, "-> recusado:", e)
