#!/usr/bin/env python3
"""Build a live GitHub activity card from the public GitHub REST API."""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = "Tashfeen-786"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "profile-activity-card",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def api(path: str) -> dict | list:
    request = urllib.request.Request(API + path, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def search_count(query: str, endpoint: str = "issues") -> int:
    encoded = urllib.parse.quote(query, safe=":")
    result = api(f"/search/{endpoint}?q={encoded}&per_page=1")
    return int(result.get("total_count", 0))


def language_bytes(repo: dict) -> dict[str, int]:
    try:
        return api(f"/repos/{USER}/{repo['name']}/languages")
    except Exception as exc:
        print(f"Skipping language stats for {repo['name']}: {exc}")
        return {}


def svg_card(stars: int, commits: int, prs: int, issues: int,
             repo_count: int, languages: list[tuple[str, int]]) -> str:
    width, height = 1180, 300
    bg, panel, border = "#0b1220", "#111c2d", "#24364b"
    white, muted, teal, copper = "#edf4fb", "#9aafc2", "#38d6c3", "#d59a69"
    colors = ["#38d6c3", "#4e9bd5", "#d59a69", "#a78bfa", "#e87979", "#a3c94a"]
    max_lang = max((n for _, n in languages), default=1)
    total = sum(n for _, n in languages) or 1
    chunks = []
    chunks.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">')
    chunks.append(f'<rect width="{width}" height="{height}" rx="22" fill="{bg}"/>')
    chunks.append(f'<rect x="12" y="12" width="600" height="276" rx="18" fill="{panel}" stroke="{border}"/>')
    chunks.append(f'<rect x="628" y="12" width="540" height="276" rx="18" fill="{panel}" stroke="{border}"/>')
    chunks.append(f'<text x="42" y="55" fill="{white}" font-family="Segoe UI,Arial,sans-serif" font-size="24" font-weight="700">{escape(USER)} · GitHub Activity</text>')
    chunks.append(f'<text x="658" y="55" fill="{white}" font-family="Segoe UI,Arial,sans-serif" font-size="24" font-weight="700">Most Used Languages</text>')

    metrics = [
        ("Total Stars Earned", stars, "☆", teal),
        ("Commits · Last 12 Months", commits, "◷", "#69b8e8"),
        ("Pull Requests", prs, "⑂", copper),
        ("Issues Opened", issues, "◎", "#b49aff"),
        ("Public Repositories", repo_count, "▣", "#77c8a9"),
    ]
    y = 96
    for label, value, symbol, color in metrics:
        chunks.append(f'<text x="48" y="{y}" fill="{color}" font-family="Segoe UI,Arial,sans-serif" font-size="21">{symbol}</text>')
        chunks.append(f'<text x="82" y="{y}" fill="{muted}" font-family="Segoe UI,Arial,sans-serif" font-size="17">{escape(label)}</text>')
        chunks.append(f'<text x="555" y="{y}" text-anchor="end" fill="{white}" font-family="Segoe UI,Arial,sans-serif" font-size="20" font-weight="700">{value:,}</text>')
        y += 37

    bar_x, bar_y, bar_w, bar_h = 660, 88, 475, 15
    chunks.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="7" fill="#26384c"/>')
    offset = 0
    for index, (name, amount) in enumerate(languages[:6]):
        segment = bar_w * amount / total
        chunks.append(f'<rect x="{bar_x + offset:.1f}" y="{bar_y}" width="{segment:.1f}" height="{bar_h}" fill="{colors[index % len(colors)]}"/>')
        offset += segment

    positions = [(660, 145), (905, 145), (660, 195), (905, 195), (660, 245), (905, 245)]
    for index, (name, amount) in enumerate(languages[:6]):
        x, y = positions[index]
        percent = amount * 100 / total
        color = colors[index % len(colors)]
        chunks.append(f'<circle cx="{x+5}" cy="{y-6}" r="5" fill="{color}"/>')
        chunks.append(f'<text x="{x+19}" y="{y}" fill="{white}" font-family="Segoe UI,Arial,sans-serif" font-size="16">{escape(name[:18])} · {percent:.1f}%</text>')
    if not languages:
        chunks.append(f'<text x="660" y="145" fill="{muted}" font-family="Segoe UI,Arial,sans-serif" font-size="16">Language data is not available yet.</text>')

    chunks.append(f'<text x="658" y="273" fill="{muted}" font-family="Segoe UI,Arial,sans-serif" font-size="12">Refreshed automatically from GitHub · UTC</text>')
    chunks.append("</svg>")
    return "\n".join(chunks)


def main() -> None:
    repos = api(f"/users/{USER}/repos?per_page=100&type=owner&sort=updated")
    repos = [repo for repo in repos if not repo.get("fork", False)]
    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repos)

    since = (datetime.now(timezone.utc) - timedelta(days=365)).date().isoformat()
    until = datetime.now(timezone.utc).date().isoformat()
    queries = [
        f"author:{USER} committer-date:{since}..{until}",
        f"author:{USER} is:pr",
        f"author:{USER} is:issue",
    ]
    with ThreadPoolExecutor(max_workers=3) as pool:
        counts = [
            pool.submit(search_count, queries[0], "commits").result(),
            pool.submit(search_count, queries[1], "issues").result(),
            pool.submit(search_count, queries[2], "issues").result(),
        ]
        language_maps = list(pool.map(language_bytes, repos))

    language_totals: dict[str, int] = {}
    for mapping in language_maps:
        for language, amount in mapping.items():
            language_totals[language] = language_totals.get(language, 0) + int(amount)
    languages = sorted(language_totals.items(), key=lambda item: item[1], reverse=True)[:6]

    output = Path("publish/github-activity.svg")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        svg_card(stars, counts[0], counts[1], counts[2], len(repos), languages),
        encoding="utf-8",
    )
    print(f"Generated live activity card: {output} ({output.stat().st_size} bytes)")
    print(f"Public non-fork repos={len(repos)}, stars={stars}, commits={counts[0]}, PRs={counts[1]}, issues={counts[2]}")


if __name__ == "__main__":
    main()
