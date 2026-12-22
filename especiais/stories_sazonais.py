"""Stories sazonais 1080x1920 (Natal e Ano Novo) com fotos reais dos jogadores do post. Zonas seguras: 240–1640."""
import sys
sys.path.insert(0, "/tmp/xmas"); sys.path.insert(0, "/tmp/ny")
import make2 as M
import ny3 as N
from PIL import Image, ImageDraw, ImageOps

W, H = 1080, 1920
f, VOLT, CREAM = M.f, M.VOLT, M.CREAM


def faces_grid(im, photos, y0, R=150, per=2):
    d = ImageDraw.Draw(im); n = len(photos)
    for i, ph in enumerate(photos):
        row, col = divmod(i, per); k = min(per, n - row * per)
        x = W * (col + 1) / (k + 1); y = y0 + row * (2 * R + 50)
        a = ImageOps.fit(Image.open(ph).convert("RGB"), (2 * R, 2 * R), centering=(.55, .4))
        m = Image.new("L", (2 * R, 2 * R), 0); ImageDraw.Draw(m).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
        d.ellipse([x - R - 8, y - R - 8, x + R + 8, y + R + 8], fill=VOLT); im.paste(a, (int(x - R), int(y - R)), m)


def xmas_story(sport, photos, out):
    P = M.PAL[sport]; M.W, M.H = W, H
    im = M.bg(sport, 77); s, c = M.layer(); M.snow(c, 160, 3); M.lights(c, 250, 230, 70, 9, 1)
    im.alpha_composite(M.to_pil(s)); M.W, M.H = 1080, 1350
    faces_grid(im, photos[:4], 860, 150, 2)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 380), P["brand"], font=f("Inter-ExtraBold.otf", 32), fill=VOLT, anchor="mm")
    d.text((W // 2, 520), "MERRY XMAS", font=f("InterDisplay-Black.otf", 150), fill=CREAM, anchor="mm")
    d.text((W // 2, 1440), "Our Christmas special is up.", font=f("Inter-SemiBold.otf", 44), fill=CREAM, anchor="mm")
    d.rounded_rectangle([W // 2 - 230, 1500, W // 2 + 230, 1580], radius=40, fill=VOLT)
    d.text((W // 2, 1540), "SEE THE NEW POST", font=f("Inter-ExtraBold.otf", 30), fill=P["bg"], anchor="mm")
    im.convert("RGB").save(out, quality=93)


def ny_story(sport, photos, year, out):
    P = M.PAL[sport]; im = Image.new("RGB", (W, H), P["bg"])
    col = N.collage(photos, W, 1100, 3); m = Image.new("L", (W, 1100), 0); md = ImageDraw.Draw(m); bs = 620
    while md.textlength(str(year)[:2], font=f("InterDisplay-Black.otf", bs)) > W - 140: bs -= 10
    md.text((W // 2, 40), str(year)[:2], font=f("InterDisplay-Black.otf", bs), fill=255, anchor="mt"); b = m.getbbox()
    md.text((W // 2, b[3] + 10), str(year)[2:], font=f("InterDisplay-Black.otf", bs), fill=255, anchor="mt")
    im.paste(col, (0, 280), m)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 260), P["brand"] + " · HAPPY NEW YEAR", font=f("Inter-ExtraBold.otf", 30), fill=VOLT, anchor="mm")
    d.text((W // 2, 1440), f"The {year} Wishlist is up.", font=f("InterDisplay-Black.otf", 64), fill=CREAM, anchor="mm")
    d.rounded_rectangle([W // 2 - 230, 1510, W // 2 + 230, 1590], radius=40, fill=VOLT)
    d.text((W // 2, 1550), "SEE THE NEW POST", font=f("Inter-ExtraBold.otf", 30), fill=P["bg"], anchor="mm")
    im.save(out, quality=93)


if __name__ == "__main__":
    R = "/tmp/xmas/real/"
    xmas_story("tennis", [R + "weronika-falkowska-DgDteLigBSA.jpg", R + "mees-rottgering-DhKbKcpjKBr.jpg", R + "matisse-bobichon-DdhRA6XDuGr.jpg", R + "joanna-garland-DgD9ZOMSjo0.jpg"], "/tmp/xmas/story-xmas-tennis.jpg")
    X = "/tmp/ny/"
    ph = [X + s + ".jpg" for s in ("moise-kouame", "laura-samson", "federico-cina", "teodora-kostovic", "rei-sakamoto", "alexandra-shubladze", "nishesh-basavareddy", "moise-kouame", "laura-samson")]
    ny_story("tennis", ph, 2027, "/tmp/ny/story-ny-tennis.jpg")
    a = Image.open("/tmp/xmas/story-xmas-tennis.jpg").resize((405, 720)); b = Image.open("/tmp/ny/story-ny-tennis.jpg").resize((405, 720))
    sh = Image.new("RGB", (830, 720), "white"); sh.paste(a, (0, 0)); sh.paste(b, (425, 0)); sh.save("/home/claude/stories-sazonais.jpg", quality=90); print("ok")
