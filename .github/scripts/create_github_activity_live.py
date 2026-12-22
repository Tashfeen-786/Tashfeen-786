#!/usr/bin/env python3
"""Generate a high-resolution animated GitHub activity panel from live public API data."""
from __future__ import annotations

import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

USER = "Tashfeen-786"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SCALE = 3
W, H = 3840, 984
LOGICAL_W, LOGICAL_H = 1280, 328
FRAMES = 30
DURATION = 120
BG = (8, 15, 27)
PANEL = (16, 29, 46)
BORDER = (41, 65, 85)
WHITE = (238, 245, 251)
MUTED = (151, 174, 193)
TEAL = (56, 214, 195)
COPPER = (213, 154, 105)
BLUE = (88, 165, 222)
PURPLE = (180, 154, 255)
GREEN = (119, 200, 169)
LANG_COLORS = [TEAL, BLUE, COPPER, PURPLE, (225, 121, 121), (163, 201, 74)]

HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "Tashfeen-786-live-profile-activity",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def api(path: str) -> dict | list:
    request = urllib.request.Request(API + path, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return __import__("json").loads(response.read().decode("utf-8"))


def search_count(query: str, endpoint: str) -> int:
    encoded = urllib.parse.quote(query, safe=":")
    result = api(f"/search/{endpoint}?q={encoded}&per_page=1")
    return int(result.get("total_count", 0))


def language_bytes(repo: dict) -> dict[str, int]:
    try:
        return api(f"/repos/{USER}/{repo['name']}/languages")
    except Exception as exc:
        print(f"Warning: skipped language totals for {repo.get('name')}: {exc}")
        return {}


def collect_data() -> dict:
    repos = api(f"/users/{USER}/repos?per_page=100&type=owner&sort=updated")
    repos = [repo for repo in repos if not repo.get("fork", False)]
    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repos)

    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=365)).date().isoformat()
    until = now.date().isoformat()
    commit_query = f"author:{USER} committer-date:{since}..{until}"
    pr_query = f"author:{USER} is:pr"
    issue_query = f"author:{USER} is:issue"

    with ThreadPoolExecutor(max_workers=25) as pool:
        futures = [
            pool.submit(search_count, commit_query, "commits"),
            pool.submit(search_count, pr_query, "issues"),
            pool.submit(search_count, issue_query, "issues"),
        ]
        commits, prs, issues = [future.result() for future in futures]
        language_futures = [pool.submit(language_bytes, repo) for repo in repos]
        language_maps = [future.result() for future in language_futures]

    totals: dict[str, int] = {}
    for mapping in language_maps:
        for name, amount in mapping.items():
            totals[name] = totals.get(name, 0) + int(amount)
    languages = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:6]

    return {
        "stars": stars,
        "commits": commits,
        "prs": prs,
        "issues": issues,
        "repos": len(repos),
        "languages": languages,
        "updated": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size=size * SCALE)


def xy(value: float) -> int:
    return int(round(value * SCALE))


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
            radius: int, fill, outline=None, width: int = 1) -> None:
    draw.rounded_rectangle(
        tuple(xy(v) for v in box),
        radius=xy(radius),
        fill=fill,
        outline=outline,
        width=xy(width),
    )


def glow_dot(layer: Image.Image, x: float, y: float, color: tuple[int, int, int],
             radius: float = 3, alpha: int = 220, blur: float = 8) -> None:
    draw = ImageDraw.Draw(layer, "RGBA")
    px, py, r = xy(x), xy(y), xy(radius)
    draw.ellipse((px-r, py-r, px+r, py+r), fill=(*color, alpha))
    halo = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse((px-xy(radius*2), py-xy(radius*2), px+xy(radius*2), py+xy(radius*2)),
               fill=(*color, max(8, alpha//4)))
    halo = halo.filter(ImageFilter.GaussianBlur(xy(blur)))
    layer.alpha_composite(halo)


def draw_base(data: dict) -> Image.Image:
    image = Image.new("RGB", (W, H))
    pixels = image.load()
    for y in range(H):
        t = y / max(1, H - 1)
        c = (
            int(BG[0] + 4*t),
            int(BG[1] + 9*t),
            int(BG[2] + 13*t),
        )
        for x in range(W):
            pixels[x, y] = c

    canvas = image.convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    # Fine technical grid in the page background.
    for x in range(18, LOGICAL_W, 34):
        draw.line((xy(x), xy(14), xy(x), xy(LOGICAL_H-14)), fill=(26, 57, 75, 75), width=1)
    for y in range(16, LOGICAL_H, 30):
        draw.line((xy(12), xy(y), xy(LOGICAL_W-12), xy(y)), fill=(24, 53, 70, 65), width=1)

    rounded(draw, (12, 12, 610, 316), 18, PANEL, BORDER, 1)
    rounded(draw, (626, 12, 1268, 316), 18, PANEL, BORDER, 1)

    # Left panel header.
    draw.text((xy(37), xy(33)), f"{USER}  ·  GitHub Activity",
              font=font(22, True), fill=WHITE)
    draw.text((xy(38), xy(60)), "LIVE PROFILE METRICS",
              font=font(10, True), fill=TEAL)

    metrics = [
        ("Total Stars Earned", data["stars"], "★", TEAL),
        ("Commits · Last 12 Months", data["commits"], "↗", BLUE),
        ("Pull Requests", data["prs"], "⑂", COPPER),
        ("Issues Opened", data["issues"], "◎", PURPLE),
        ("Public Repositories", data["repos"], "▣", GREEN),
    ]
    y = 99
    for label, value, symbol, color in metrics:
        draw.text((xy(40), xy(y-1)), symbol, font=font(17, True), fill=color)
        draw.text((xy(76), xy(y)), label, font=font(14), fill=MUTED)
        value_text = f"{value:,}"
        draw.text((xy(568), xy(y-1)), value_text,
                  font=font(16, True), fill=WHITE, anchor="ra")
        draw.line((xy(76), xy(y+17), xy(568), xy(y+17)),
                  fill=(39, 62, 80, 145), width=xy(1))
        y += 42

    draw.text((xy(39), xy(303)), "PUBLIC GITHUB DATA  •  ROLLING 12-MONTH COMMIT WINDOW",
              font=font(8), fill=(117, 147, 166))

    # Right panel and language distribution.
    draw.text((xy(653), xy(33)), "Most Used Languages",
              font=font(22, True), fill=WHITE)
    draw.text((xy(654), xy(60)), "LANGUAGE SHARE ACROSS PUBLIC REPOSITORIES",
              font=font(10, True), fill=TEAL)

    bar = (654, 88, 1239, 105)
    rounded(draw, bar, 8, (38, 56, 76))
    languages = data["languages"][:6]
    total = sum(value for _, value in languages) or 1
    offset = 654
    for index, (name, amount) in enumerate(languages):
        segment = 585 * amount / total
        x1, x2 = xy(offset), xy(offset + segment)
        draw.rectangle((x1, xy(88), x2, xy(105)),
                       fill=LANG_COLORS[index % len(LANG_COLORS)])
        offset += segment

    # Language legend, two columns.
    positions = [(654, 147), (950, 147), (654, 195), (950, 195), (654, 243), (950, 243)]
    for index, (name, amount) in enumerate(languages):
        x, y = positions[index]
        color = LANG_COLORS[index % len(LANG_COLORS)]
        percent = amount * 100 / total
        draw.ellipse((xy(x), xy(y-7), xy(x+11), xy(y+4)), fill=color)
        label = f"{name[:20]}  {percent:.1f}%"
        draw.text((xy(x+20), xy(y-11)), label, font=font(12), fill=WHITE)

    if not languages:
        draw.text((xy(654), xy(147)), "Language statistics are not available yet.",
                  font=font(13), fill=MUTED)

    draw.text((xy(654), xy(303)), f"UPDATED {data['updated']}",
              font=font(8), fill=(117, 147, 166))

    # Fixed decorative circuitry and a graph baseline make the card feel like a dashboard.
    draw.line((xy(38), xy(279), xy(580), xy(279)),
              fill=(43, 76, 94, 170), width=xy(1))
    for index in range(25):
        x = 40 + index * 22
        y = 279 - (index % 5) * 2
        draw.ellipse((xy(x-1), xy(y-1), xy(x+1), xy(y+1)),
                     fill=(44, 121, 137, 135))
    return canvas


def make_frame(base: Image.Image, data: dict, frame_index: int) -> Image.Image:
    phase = frame_index / FRAMES
    angle = 2 * 3.141592653589793 * phase
    canvas = base.copy()

    # Animated light sweep across the language bar.
    sweep_x = 654 + (585 + 80) * phase - 40
    sweep = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sweep)
    left = xy(sweep_x)
    sd.polygon(
        [(left-xy(28), xy(88)), (left, xy(88)), (left+xy(58), xy(105)), (left+xy(30), xy(105))],
        fill=(255, 255, 255, 80),
    )
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((xy(654), xy(88), xy(1239), xy(105)), radius=xy(8), fill=255)
    sweep.putalpha(ImageChops.multiply(sweep.getchannel("A"), mask))
    canvas.alpha_composite(sweep)

    # Slow scan line across the metrics panel.
    scan_x = xy(36 + phase * 550)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.line((scan_x, xy(80), scan_x + xy(35), xy(281)), fill=(56, 214, 195, 70), width=xy(2))
    gd.ellipse((scan_x-xy(4), xy(277), scan_x+xy(4), xy(285)), fill=(56, 214, 195, 170))
    glow = glow.filter(ImageFilter.GaussianBlur(xy(6)))
    canvas.alpha_composite(glow)

    # Gentle breathing status light; numbers and labels remain sharp and stable.
    pulse = 0.5 + 0.5 * __import__("math").sin(angle)
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_dot(glow_layer, 594, 36, TEAL, radius=2.4 + pulse, alpha=int(100 + 80*pulse), blur=5)
    canvas.alpha_composite(glow_layer)

    # Moving ticker line with a warm leading light.
    draw = ImageDraw.Draw(canvas, "RGBA")
    tx = xy(30 + 560 * phase)
    draw.line((tx, xy(290), min(tx+xy(46), xy(590)), xy(290)),
              fill=(56, 214, 195, 90), width=xy(2))
    draw.ellipse((tx-xy(3), xy(287), tx+xy(3), xy(293)),
                 fill=(*COPPER, 210))
    return canvas.convert("RGB")


def main() -> None:
    data = collect_data()
    print(
        f"Live data: stars={data['stars']}, commits={data['commits']}, "
        f"prs={data['prs']}, issues={data['issues']}, repos={data['repos']}, "
        f"languages={len(data['languages'])}, updated={data['updated']}"
    )

    base = draw_base(data)
    frames = [make_frame(base, data, index) for index in range(FRAMES)]

    # Shared palette keeps the teal/copper gradients visually stable between frames.
    palette = frames[0].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    indexed_frames = [
        frame.quantize(palette=palette, dither=Image.Dither.NONE)
        for frame in frames
    ]

    output = Path("publish/github-activity-live.gif")
    output.parent.mkdir(parents=True, exist_ok=True)
    indexed_frames[0].save(
        output,
        save_all=True,
        append_images=indexed_frames[1:],
        duration=DURATION,
        loop=0,
        optimize=True,
        disposal=1,
    )

    with Image.open(output) as check:
        if check.n_frames != FRAMES or check.size != (W, H):
            raise RuntimeError(f"Unexpected output GIF: {check.size}, {check.n_frames} frames")
        print(
            f"Generated {output}: {check.width}x{check.height}, "
            f"{check.n_frames} frames, {output.stat().st_size} bytes"
        )


if __name__ == "__main__":
    from PIL import ImageChops
    main()
