"""Generate dark and light SVG charts for 30-day GitHub activity and top public languages."""
from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "title": "#f0f6fc",
        "text": "#c9d1d9",
        "muted": "#8b949e",
        "grid": "#21262d",
        "line": "#10b981",
        "point": "#38bdf8",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "title": "#0f172a",
        "text": "#334155",
        "muted": "#64748b",
        "grid": "#e2e8f0",
        "line": "#059669",
        "point": "#0284c7",
    },
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def fetch_graphql(login: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "princenzmw-profile-updater",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    out = subprocess.check_output(
        ["gh", "api", "graphql", "-F", f"login={login}", "-f", f"query={QUERY}"],
        text=True,
    )
    return json.loads(out)


def build_activity_svg(days: list[dict], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 620, 260
    pad_l, pad_r, pad_t, pad_b = 44, 20, 52, 36
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    counts = [d["contributionCount"] for d in days]
    total = sum(counts)
    ymax = max(4, max(counts))
    # Round ymax up to a clean multiple of 4
    ymax = ((ymax + 3) // 4) * 4

    pts = []
    n = max(1, len(counts) - 1)
    for i, c in enumerate(counts):
        x = pad_l + (i / n) * pw
        y = pad_t + ph - (c / ymax) * ph
        pts.append((x, y))

    poly_line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_pts = f"{pad_l:.1f},{pad_t + ph:.1f} " + poly_line + f" {pad_l + pw:.1f},{pad_t + ph:.1f}"

    grid_lines = []
    for k in range(5):
        val = int(ymax * k / 4)
        gy = pad_t + ph - (k / 4) * ph
        grid_lines.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" stroke="{t["grid"]}" stroke-width="1"/>')
        grid_lines.append(f'<text x="{pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="10" fill="{t["muted"]}">{val}</text>')

    x_labels = []
    for idx in [0, 7, 14, 21, len(days) - 1]:
        if 0 <= idx < len(days):
            lx = pad_l + (idx / n) * pw
            lbl = days[idx]["date"][5:]
            x_labels.append(f'<text x="{lx:.1f}" y="{h - 12}" text-anchor="middle" font-size="10" fill="{t["muted"]}">{lbl}</text>')

    dots = [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{t["point"]}"/>' for x, y in pts]

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="30-Day Contribution Activity">
  <style>text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}</style>
  <rect width="{w}" height="{h}" rx="8" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="20" y="28" font-size="14" font-weight="600" fill="{t["title"]}">30-Day Contribution Activity</text>
  <text x="{w - 20}" y="28" text-anchor="end" font-size="12" fill="{t["muted"]}">{total} contributions</text>
  {"".join(grid_lines)}
  <polygon points="{area_pts}" fill="{t["line"]}" fill-opacity="0.18"/>
  <polyline fill="none" stroke="{t["line"]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" points="{poly_line}"/>
  {"".join(dots)}
  {"".join(x_labels)}
</svg>
'''


def build_langs_svg(top_langs: list[tuple[str, int, str]], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 360, 260
    total = max(1, sum(sz for _, sz, _ in top_langs))
    bar_x, bar_y, bar_w, bar_h = 20, 56, w - 40, 12

    segs = []
    cur_x = float(bar_x)
    for i, (name, sz, color) in enumerate(top_langs):
        sw = (sz / total) * bar_w
        if i == len(top_langs) - 1:
            sw = (bar_x + bar_w) - cur_x
        segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{max(1.0, sw):.1f}" height="{bar_h}" fill="{color}"/>')
        cur_x += sw

    rows = []
    for idx, (name, sz, color) in enumerate(top_langs):
        pct = (sz / total) * 100
        col = idx % 2
        row = idx // 2
        rx = 20 + col * 165
        ry = 98 + row * 48
        rows.append(f'<circle cx="{rx + 5}" cy="{ry}" r="5" fill="{color}"/>')
        rows.append(f'<text x="{rx + 16}" y="{ry + 4}" font-size="12" font-weight="600" fill="{t["text"]}">{name}</text>')
        rows.append(f'<text x="{rx + 16}" y="{ry + 20}" font-size="11" fill="{t["muted"]}">{pct:.1f}%</text>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Most Used Languages">
  <style>text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}</style>
  <rect width="{w}" height="{h}" rx="8" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="20" y="30" font-size="14" font-weight="600" fill="{t["title"]}">Most Used Languages</text>
  <clipPath id="bar-clip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/></clipPath>
  <g clip-path="url(#bar-clip)">{"".join(segs)}</g>
  {"".join(rows)}
</svg>
'''


def main() -> None:
    login = os.environ.get("GITHUB_LOGIN", "princenzmw")
    payload = fetch_graphql(login)
    if "data" not in payload or not payload["data"].get("user"):
        raise RuntimeError(f"GitHub GraphQL query failed for {login}: {payload}")
    data = payload["data"]["user"]
    days = [
        d
        for w in data["contributionsCollection"]["contributionCalendar"]["weeks"]
        for d in w["contributionDays"]
    ][-30:]

    langs: dict[str, tuple[int, str]] = {}
    for repo in data["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#8b949e"
            prev = langs.get(name, (0, color))[0]
            langs[name] = (prev + edge["size"], color)

    top_langs = [(k, v[0], v[1]) for k, v in sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]]

    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme_name in ("dark", "light"):
        (ASSETS / f"activity-{theme_name}.svg").write_text(build_activity_svg(days, theme_name), encoding="utf-8")
        (ASSETS / f"langs-{theme_name}.svg").write_text(build_langs_svg(top_langs, theme_name), encoding="utf-8")
    print("Updated activity-{dark,light}.svg and langs-{dark,light}.svg")


if __name__ == "__main__":
    main()
