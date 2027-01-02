#!/usr/bin/env python3
"""Make a short vertical (1080x1920) slideshow video and captions for DealVault deals.

Free: uses ImageMagick + ffmpeg on a GitHub Actions runner. Posts nothing.
Usage: python3 video/make_deal_video.py DEAL_ID [DEAL_ID ...]   (or "newest" for today's newest deal)
Output: out/<id>.mp4 and out/<id>.json (tiktok + facebook captions).
"""
import datetime, json, os, re, subprocess, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
LIVE = "https://www.dealvault.us/deals.json"
W, H = 1080, 1920
BG, GOLD, GREY = "#0d0f14", "#f5b301", "#9aa0aa"
FONT = next((f for f in ["/usr/share/fonts/opentype/inter/Inter-Bold.otf",
                         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if os.path.exists(f)), "DejaVu-Sans-Bold")

STORE_TAGS = {"Target": "#targetdeals", "The Home Depot": "#homedepotdeals"}
CATEGORY_TAGS = {
    "electronics": ["#techdeals"], "kitchen": ["#kitchendeals"], "tools": ["#tooldeals"],
    "home-improvement": ["#homeimprovement"], "clothing": ["#fashiondeals"],
    "outdoor": ["#outdoorgear"], "other": ["#homedeals"],
}
KEYWORD_TAGS = [
    (r"air fryer", "#airfryer"), (r"headphone", "#headphones"), (r"blender", "#blender"),
    (r"roku|streaming", "#streaming"), (r"christmas|holiday", "#christmasdecor"),
    (r"ryobi|dewalt|chainsaw|battery", "#powertools"), (r"ladder", "#diy"),
    (r"snow|gore-tex|snowboard", "#snowboarding"), (r"pilates|yoga|dumbbell|reformer", "#pilates"),
    (r"blind|wader|hunting", "#huntinggear"), (r"women's", "#womensfashion"),
    (r"jeans", "#jeans"), (r"sweater|knit", "#sweaterweather"), (r"photo frame", "#giftideas"),
]


def short_title(deal):
    """Product name without the part in brackets and without 'Women's/Men's', cut to ~60 chars."""
    if deal.get("hook_name"):
        return deal["hook_name"]
    name = re.sub(r"\s*[\(\[].*?[\)\]]", "", deal["name"]).strip()
    name = re.sub(r"\b(Women's|Men's|Kids')\s+", "", name)
    if len(name) <= 60:
        return name
    words, out = name.split(), ""
    for w in words:
        if len(out) + len(w) + 1 > 60:
            break
        out = (out + " " + w).strip()
    return out


def hashtags(deal):
    tags = []
    text = deal["name"].lower()
    for pat, tag in KEYWORD_TAGS:
        if re.search(pat, text) and tag not in tags:
            tags.append(tag)
    tags = tags[:2]
    tags += CATEGORY_TAGS.get(deal.get("category", ""), [])
    if deal.get("store") in STORE_TAGS:
        tags.append(STORE_TAGS[deal["store"]])
    tags.append("#dealsoftheday")
    seen, out = set(), []
    for t in tags:
        if t not in seen:
            seen.add(t); out.append(t)
    return out[:5]


def checked_text(deal):
    try:
        d = datetime.date.fromisoformat(deal.get("checked", ""))
        return d.strftime("%b ") + str(d.day)
    except ValueError:
        return "today"


def captions(deal):
    title, store = short_title(deal), deal["store"]
    short = deal.get("short", "")
    hook = f"{deal['pct']}% off: {title} for ${deal['now']} at {store} (was ${deal['was']})."
    proof = f"Price checked on {store}'s own site {checked_text(deal)}. Prices change, so check before you buy."
    aff = "\nAffiliate link: DealVault may earn a commission." if deal.get("aff_url") else ""
    tags = " ".join(hashtags(deal))
    fb = f"{hook}\n\n{proof}\n\nGet it: https://www.dealvault.us/{short}{aff}\n\n{tags}"
    tt = f"{hook}\n\n{proof}\n\nType dealvault.us/{short} for the link.{aff}\n\n{tags}"
    return {"facebook": fb, "tiktok": tt, "hashtags": tags}


def run(cmd):
    subprocess.run(cmd, check=True)


def get_image(deal, path):
    img = deal["img"]
    local = None
    m = re.match(r"https://www\.dealvault\.us/img/(.+)$", img)
    if m:
        local = os.path.join(ROOT, "storefront", "img", m.group(1))
    if local and os.path.exists(local):
        run(["convert", local, "-background", "white", "-flatten", path])
        return
    req = urllib.request.Request(img, headers={"User-Agent": "Mozilla/5.0 DealVault video maker"})
    with urllib.request.urlopen(req, timeout=30) as r, open(path + ".src", "wb") as f:
        f.write(r.read())
    run(["convert", path + ".src", "-background", "white", "-flatten", path])


def text_box(width, height, size, color, text, gravity="center"):
    return ["(", "-size", f"{width}x{height}", "-background", "none", "-fill", color, "-font", FONT,
            "-pointsize", str(size), "-gravity", gravity, f"caption:{text}", ")"]


def frames(deal, img, d):
    title, store, short = short_title(deal), deal["store"], deal.get("short", "")
    f1, f2, f3, f4 = (os.path.join(d, f"f{i}.png") for i in range(1, 5))
    # 1. hook
    run(["convert", "-size", f"{W}x{H}", f"xc:{BG}",
         *text_box(960, 170, 150, GOLD, f"{deal['pct']}% OFF"), "-gravity", "north", "-geometry", "+0+170", "-composite",
         *text_box(960, 290, 66, "white", title), "-gravity", "north", "-geometry", "+0+340", "-composite",
         "(", img, "-resize", "760x760", ")", "-gravity", "north", "-geometry", "+0+660", "-composite",
         *text_box(960, 120, 60, "white", f"at {store}"), "-gravity", "north", "-geometry", "+0+1470", "-composite",
         *text_box(960, 90, 50, GREY, "Wait for the price..."), "-gravity", "south", "-geometry", "+0+180", "-composite",
         f1])
    # 2. price
    run(["convert", "-size", f"{W}x{H}", f"xc:{BG}",
         "(", img, "-resize", "700x700", ")", "-gravity", "north", "-geometry", "+0+170", "-composite",
         *text_box(960, 110, 80, GREY, f"Was ${deal['was']}"), "-gravity", "north", "-geometry", "+0+950", "-composite",
         *text_box(960, 190, 160, "white", f"${deal['now']}"), "-gravity", "north", "-geometry", "+0+1070", "-composite",
         "(", "-size", "560x150", f"xc:{GOLD}", "-fill", BG, "-font", FONT, "-pointsize", "96", "-gravity", "center",
         "-annotate", "+0+0", f"{deal['pct']}% OFF", ")", "-gravity", "north", "-geometry", "+0+1300", "-composite",
         *text_box(960, 100, 60, "white", f"at {store}"), "-gravity", "north", "-geometry", "+0+1500", "-composite",
         f2])
    # 3. proof
    run(["convert", "-size", f"{W}x{H}", f"xc:{BG}",
         *text_box(960, 120, 80, "white", "Real price check"), "-gravity", "north", "-geometry", "+0+560", "-composite",
         *text_box(960, 260, 70, GOLD, f"{store}'s own site lists it at ${deal['was']}"), "-gravity", "north", "-geometry", "+0+720", "-composite",
         *text_box(960, 220, 64, "white", f"Checked {checked_text(deal)}. Deals like this go fast."), "-gravity", "north", "-geometry", "+0+1060", "-composite",
         f3])
    # 4. link
    run(["convert", "-size", f"{W}x{H}", f"xc:{BG}",
         *text_box(960, 120, 84, "white", "Get the link:"), "-gravity", "north", "-geometry", "+0+560", "-composite",
         *text_box(1000, 150, 100, GOLD, f"dealvault.us/{short}"), "-gravity", "north", "-geometry", "+0+700", "-composite",
         *text_box(960, 220, 64, "white", "Follow for new 40%+ off deals every day"), "-gravity", "north", "-geometry", "+0+980", "-composite",
         f4])
    return f1, f2, f3, f4


def video(fr, out):
    f1, f2, f3, f4 = fr
    run(["ffmpeg", "-y", "-loglevel", "error",
         "-loop", "1", "-t", "3", "-i", f1, "-loop", "1", "-t", "4.5", "-i", f2,
         "-loop", "1", "-t", "3.5", "-i", f3, "-loop", "1", "-t", "3.5", "-i", f4,
         "-filter_complex",
         "[0]scale=1080:1920,zoompan=z='min(zoom+0.0012,1.08)':d=90:s=1080x1920:fps=30,setsar=1[a];"
         "[1]scale=1080:1920,zoompan=z='min(zoom+0.0008,1.06)':d=135:s=1080x1920:fps=30,setsar=1[b];"
         "[2]fps=30,scale=1080:1920,setsar=1[c];[3]fps=30,scale=1080:1920,setsar=1[d];"
         "[a][b]xfade=transition=slideleft:duration=0.4:offset=2.6[ab];"
         "[ab][c]xfade=transition=fade:duration=0.4:offset=6.7[abc];"
         "[abc][d]xfade=transition=slideup:duration=0.4:offset=9.8,format=yuv420p[v]",
         "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-movflags", "+faststart", "-r", "30", out])


def load_deals():
    path = os.environ.get("DEALS_JSON")
    if path:
        return json.load(open(path))["deals"]
    req = urllib.request.Request(LIVE + "?t=" + str(int(datetime.datetime.now().timestamp())),
                                 headers={"User-Agent": "DealVault video maker"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["deals"]


def main(ids):
    deals = load_deals()
    by_id = {d["id"]: d for d in deals}
    if ids == ["newest"]:
        ids = [sorted(deals, key=lambda d: d.get("added", ""))[-1]["id"]]
    os.makedirs(OUT, exist_ok=True)
    made = []
    for i in ids:
        deal = by_id.get(i)
        if not deal or not re.fullmatch(r"[a-z0-9-]{1,80}", i):
            print(f"skip {i}: not a live deal"); continue
        work = os.path.join(OUT, "work-" + i)
        os.makedirs(work, exist_ok=True)
        img = os.path.join(work, "product.png")
        get_image(deal, img)
        fr = frames(deal, img, work)
        mp4 = os.path.join(OUT, f"{i}.mp4")
        video(fr, mp4)
        with open(os.path.join(OUT, f"{i}.json"), "w") as f:
            json.dump({"id": i, "video": f"{i}.mp4", **captions(deal)}, f, indent=2)
        made.append(i)
        print(f"made {mp4}")
    if not made:
        sys.exit("no videos made")


if __name__ == "__main__":
    main(sys.argv[1:] or ["newest"])
