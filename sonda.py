import json, ig_api
out=[]
for p in json.load(open("autorizadas/lista.json")):
    acc=p["sport"]; uid=ig_api.user_id(acc)
    d=ig_api._req("GET",uid,acc,fields="business_discovery.username(%s){media.limit(40){media_type,media_product_type,media_url,thumbnail_url,timestamp,permalink,caption,like_count}}"%p["handle"].lstrip("@"))
    for m in ((d.get("business_discovery") or {}).get("media") or {}).get("data") or []:
        if m.get("media_type")=="VIDEO" and m.get("media_url") and m["timestamp"]>="2026-07-01":
            out.append(dict(sport=acc,name=p["name"],handle=p["handle"],**{k:m.get(k) for k in("timestamp","permalink","caption","like_count","media_url")}))
import os,requests,subprocess
os.makedirs("v",exist_ok=True)
out.sort(key=lambda x:x["timestamp"],reverse=True)
for i,x in enumerate(out[:24]):
    f=f"v/{i:02d}.mp4"
    try:
        open(f,"wb").write(requests.get(x.pop("media_url"),timeout=120).content)
        r=subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_type,width,height:format=duration","-of","json",f],capture_output=True,text=True).stdout
        x["file"]=f; x["probe"]=json.loads(r); x["mb"]=round(os.path.getsize(f)/1e6,1)
        n=max(1,float(x["probe"]["format"]["duration"]))
        subprocess.run(["ffmpeg","-y","-v","error","-i",f,"-vf",f"fps=6/{n},scale=200:-2,tile=6x1","-frames:v","1",f"v/{i:02d}.jpg"])
        if x["mb"]>45: os.remove(f)
    except Exception as e: x["err"]=str(e)[:80]
for x in out: x.pop("media_url",None)
json.dump(out,open("v/lista.json","w"),ensure_ascii=False,indent=1); print(len(out),"videos")
