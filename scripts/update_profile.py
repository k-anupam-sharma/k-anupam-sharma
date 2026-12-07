#!/usr/bin/env python3
"""
Auto-updates GitHub profile SVG cards and README recent-activity section
for @k-anupam-sharma using live GitHub data (GraphQL with token, or public REST/HTML fallback).
Zero external Python dependencies required.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "k-anupam-sharma")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"

# Palette unified with profile-banner.gif
BG = "#0C182E"
CARD = "#112642"
BORDER = "#2C4461"
BORDER_ACCENT = "#3E7291"
CYAN = "#84D6E6"
CYAN_MID = "#4FB3CF"
CYAN_DIM = "#2D7EA3"
CYAN_DEEP = "#1D4B6E"
WHITE = "#FFFFFF"
TEXT = "#E8F2FC"
MUTED = "#9AAAC2"
DIM = "#647B99"

HEAT_COLORS = [CARD, CYAN_DEEP, CYAN_DIM, CYAN_MID, CYAN]


def http_get(url: str, token: str | None = None, accept: str = "application/vnd.github+json") -> str:
    headers = {"User-Agent": f"{USERNAME}-profile-sync", "Accept": accept}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def graphql_query(query: str, variables: dict, token: str) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "User-Agent": f"{USERNAME}-profile-sync",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]


def compute_streaks(days: list[tuple[str, int]]) -> tuple[int, int, str, str]:
    """Return (current_streak, longest_streak, current_range, longest_range) from sorted (YYYY-MM-DD, count)."""
    if not days:
        return 0, 0, "No recent activity", "No streak yet"

    longest = 0
    longest_start = longest_end = ""
    cur = 0
    cur_start = ""
    for d_str, cnt in days:
        if cnt > 0:
            if cur == 0:
                cur_start = d_str
            cur += 1
            if cur >= longest:
                longest = cur
                longest_start, longest_end = cur_start, d_str
        else:
            cur = 0

    # Current streak allows today (last day) to be 0 if yesterday had activity
    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0:
        idx -= 1
    current_streak = 0
    curr_end = days[idx][0] if idx >= 0 else ""
    curr_start = curr_end
    while idx >= 0 and days[idx][1] > 0:
        current_streak += 1
        curr_start = days[idx][0]
        idx -= 1

    def fmt_range(s: str, e: str) -> str:
        if not s:
            return "No active days"
        ds = dt.date.fromisoformat(s).strftime("%b %d")
        de = dt.date.fromisoformat(e).strftime("%b %d")
        return ds if ds == de else f"{ds} – {de}"

    return (
        current_streak,
        longest,
        fmt_range(curr_start, curr_end) if current_streak > 0 else "Active soon",
        fmt_range(longest_start, longest_end) if longest > 0 else "No streak yet",
    )


def fetch_via_graphql(token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            description
            url
            stargazerCount
            forkCount
            pushedAt
            primaryLanguage { name }
            languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
        allPublicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) {
          totalCount
        }
        pinnedItems(first: 6, types: REPOSITORY) {
          nodes {
            ... on Repository {
              name
              description
              url
              stargazerCount
              primaryLanguage { name }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    u = graphql_query(query, {"login": USERNAME}, token)["user"]
    repos = u["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)

    lang_bytes: dict[str, int] = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

    days: list[tuple[str, int]] = []
    weeks: list[list[tuple[str, int, int]]] = []
    for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
        wk_days = []
        for d in wk["contributionDays"]:
            cnt = d["contributionCount"]
            days.append((d["date"], cnt))
            lvl = 0 if cnt == 0 else (1 if cnt <= 2 else (2 if cnt <= 5 else (3 if cnt <= 10 else 4)))
            wk_days.append((d["date"], cnt, lvl))
        weeks.append(wk_days)

    cur_s, long_s, cur_rng, long_rng = compute_streaks(days)

    return {
        "public_repos": u["allPublicRepos"]["totalCount"],
        "original_repos": u["repositories"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "total_stars": total_stars,
        "total_contributions": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "current_streak": cur_s,
        "longest_streak": long_s,
        "current_range": cur_rng,
        "longest_range": long_rng,
        "lang_bytes": lang_bytes,
        "weeks": weeks,
        "recent_repos": [r for r in repos if r["name"].lower() != USERNAME.lower()],
        "pinned_repos": u["pinnedItems"]["nodes"],
    }


def fetch_via_public_fallback(token: str | None = None) -> dict:
    user = json.loads(http_get(f"https://api.github.com/users/{USERNAME}", token))
    repos = json.loads(http_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed", token))
    non_forks = [r for r in repos if not r.get("fork")]
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)

    lang_bytes: dict[str, int] = {}
    for r in non_forks[:25]:
        try:
            langs = json.loads(http_get(r["languages_url"], token))
            for k, v in langs.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            if r.get("language"):
                lang_bytes[r["language"]] = lang_bytes.get(r["language"], 0) + 1

    # Scrape public contributions calendar
    contrib_html = http_get(f"https://github.com/users/{USERNAME}/contributions", accept="text/html")
    heading = re.findall(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", contrib_html)
    total_contribs = int(heading[0].replace(",", "")) if heading else 0

    # Match tooltip id -> count, then parse each <td> tag regardless of attribute order
    tip_counts = {}
    for tid, cnt_txt in re.findall(r'for="([^"]+)"[^>]*>\s*(\d+|No)\s+contributions?\s+on\s+', contrib_html):
        tip_counts[tid] = 0 if cnt_txt == "No" else int(cnt_txt)

    day_list: list[tuple[str, int, int]] = []
    for tag in re.findall(r'<td\b[^>]*data-date="\d{4}-\d{2}-\d{2}"[^>]*>', contrib_html):
        m_date = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        m_lvl = re.search(r'data-level="(\d)"', tag)
        m_id = re.search(r'id="(contribution-day-component-[^"]+)"', tag)
        if not m_date or not m_lvl:
            continue
        d_str = m_date.group(1)
        lvl = int(m_lvl.group(1))
        cnt = tip_counts.get(m_id.group(1), lvl) if m_id else lvl
        day_list.append((d_str, cnt, lvl))

    day_list.sort(key=lambda x: x[0])
    days_for_streak = [(d, c) for d, c, _ in day_list]
    cur_s, long_s, cur_rng, long_rng = compute_streaks(days_for_streak)

    # Group into calendar weeks (Sun-Sat or 7-day chunks aligned to Sunday)
    weeks: list[list[tuple[str, int, int]]] = []
    cur_week: list[tuple[str, int, int]] = []
    for d_str, cnt, lvl in day_list:
        wd = dt.date.fromisoformat(d_str).weekday()  # Mon=0 .. Sun=6
        if wd == 6 and cur_week:
            weeks.append(cur_week)
            cur_week = []
        cur_week.append((d_str, cnt, lvl))
    if cur_week:
        weeks.append(cur_week)

    recent = []
    for r in non_forks:
        if r["name"].lower() == USERNAME.lower():
            continue
        recent.append({
            "name": r["name"],
            "description": r.get("description") or "",
            "url": r["html_url"],
            "stargazerCount": r.get("stargazers_count", 0),
            "pushedAt": r.get("pushed_at", ""),
            "primaryLanguage": {"name": r["language"]} if r.get("language") else None,
        })

    return {
        "public_repos": user["public_repos"],
        "original_repos": len(non_forks),
        "followers": user["followers"],
        "total_stars": total_stars,
        "total_contributions": total_contribs,
        "current_streak": cur_s,
        "longest_streak": long_s,
        "current_range": cur_rng,
        "longest_range": long_rng,
        "lang_bytes": lang_bytes,
        "weeks": weeks,
        "recent_repos": recent,
        "pinned_repos": [],
    }


def pixel_frame(w: int, h: int, title: str, subtitle: str, tag: str) -> str:
    return f'''  <rect width="{w}" height="{h}" rx="8" fill="{BG}"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="7" fill="none" stroke="{BORDER}" stroke-width="1.5"/>
  <!-- Pixel corner brackets matching profile-banner.gif -->
  <path d="M1 16V1H16M{w-16} 1H{w-1}V16M{w-1} {h-16}V{h-1}H{w-16}M16 {h-1}H1V{h-16}" stroke="{CYAN}" stroke-width="2" stroke-linecap="square"/>
  <text x="26" y="34" fill="{WHITE}" font-family="'Cascadia Mono','JetBrains Mono',Consolas,monospace" font-size="16" font-weight="700" letter-spacing="1.2">{html.escape(title)}</text>
  <text x="26" y="53" fill="{MUTED}" font-family="'Segoe UI',Inter,Arial,sans-serif" font-size="12">{html.escape(subtitle)}</text>
  <text x="{w-26}" y="34" text-anchor="end" fill="{CYAN}" font-family="'Cascadia Mono','JetBrains Mono',Consolas,monospace" font-size="11" letter-spacing="1">{html.escape(tag)}</text>
  <line x1="26" y1="68" x2="{w-26}" y2="68" stroke="{BORDER}" stroke-width="1"/>'''


def build_stats_svg(data: dict) -> str:
    w, h = 600, 220
    contribs = f"{data['total_contributions']:,}"
    repos = str(data["public_repos"])
    stars = str(data["total_stars"])
    followers = str(data["followers"])
    cur_s = f"{data['current_streak']}d"
    long_s = f"{data['longest_streak']}d"

    cells = [
        ("CONTRIBUTIONS", contribs, "Last 12 months", CYAN),
        ("PUBLIC REPOS", repos, f"{data['original_repos']} original builds", WHITE),
        ("LONGEST STREAK", long_s, data["longest_range"], CYAN),
        ("CURRENT STREAK", cur_s, f"{stars} ★ · {followers} followers", WHITE),
    ]

    boxes = []
    box_w = 128
    gap = 12
    start_x = 26
    for i, (lbl, val, sub, val_col) in enumerate(cells):
        bx = start_x + i * (box_w + gap)
        boxes.append(f'''  <rect x="{bx}" y="86" width="{box_w}" height="106" rx="4" fill="{CARD}" stroke="{BORDER_ACCENT}" stroke-width="1"/>
  <text x="{bx+12}" y="108" fill="{CYAN}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10" letter-spacing="0.8">{html.escape(lbl)}</text>
  <text x="{bx+12}" y="150" fill="{val_col}" font-family="'Segoe UI',Inter,Arial,sans-serif" font-size="30" font-weight="800">{html.escape(val)}</text>
  <text x="{bx+12}" y="176" fill="{MUTED}" font-family="'Segoe UI',Inter,Arial,sans-serif" font-size="10.5">{html.escape(sub)}</text>''')

    body = "\n".join(boxes)
    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{pixel_frame(w, h, "GITHUB STATS", "Live public activity & consistency", "AUTO-SYNC")}
{body}
</svg>
'''


def build_languages_svg(data: dict) -> str:
    w, h = 600, 220
    # Filter out markup noise if needed, keep top 5 languages by code bytes
    ignore = {"CSS", "Dockerfile", "Makefile", "Batchfile", "Shell"}
    filtered = [(k, v) for k, v in data["lang_bytes"].items() if k not in ignore and v > 0]
    if not filtered:
        filtered = list(data["lang_bytes"].items())
    filtered.sort(key=lambda x: -x[1])
    top = filtered[:5]
    total_b = sum(v for _, v in top) or 1

    bar_colors = [CYAN, "#5EC2DA", "#3FA6C5", "#2D7EA3", "#9AAAC2"]
    rows_svg = []
    bar_max_w = 340
    for idx, (lang, bcount) in enumerate(top):
        pct = (bcount / total_b) * 100.0
        ry = 94 + idx * 23
        fill_w = max(8, int(round((pct / 100.0) * bar_max_w)))
        col = bar_colors[idx % len(bar_colors)]
        rows_svg.append(f'''  <text x="26" y="{ry+11}" fill="{TEXT}" font-family="'Cascadia Mono',Consolas,monospace" font-size="12" font-weight="600">{html.escape(lang)}</text>
  <rect x="150" y="{ry+1}" width="{bar_max_w}" height="11" rx="2" fill="{CARD}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="150" y="{ry+1}" width="{fill_w}" height="11" rx="2" fill="{col}"/>
  <text x="574" y="{ry+11}" text-anchor="end" fill="{MUTED}" font-family="'Cascadia Mono',Consolas,monospace" font-size="11.5">{pct:.1f}%</text>''')

    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{pixel_frame(w, h, "TOP LANGUAGES", "Weighted by code volume across original repositories", "NON-FORK REPOS")}
{chr(10).join(rows_svg)}
</svg>
'''


def build_activity_svg(data: dict) -> str:
    w, h = 1200, 228
    weeks = data["weeks"][-52:]  # last 52 weeks
    cell_sz = 14
    cell_gap = 4
    step = cell_sz + cell_gap
    grid_x = 64
    grid_y = 84

    # Weekday labels
    labels = f'''  <text x="26" y="{grid_y + 1*step + 11}" fill="{MUTED}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10">MON</text>
  <text x="26" y="{grid_y + 3*step + 11}" fill="{MUTED}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10">WED</text>
  <text x="26" y="{grid_y + 5*step + 11}" fill="{MUTED}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10">FRI</text>'''

    rects = []
    active_days = 0
    for wi, wk in enumerate(weeks):
        x = grid_x + wi * step
        for d_str, cnt, lvl in wk:
            if cnt > 0:
                active_days += 1
            wd = dt.date.fromisoformat(d_str).weekday()  # Mon=0 .. Sun=6
            row_sun0 = (wd + 1) % 7  # Sun=0, Mon=1 .. Sat=6
            y = grid_y + row_sun0 * step
            col = HEAT_COLORS[min(4, max(0, lvl))]
            rects.append(f'<rect x="{x}" y="{y}" width="{cell_sz}" height="{cell_sz}" rx="2" fill="{col}"/>')

    # Summary strip on right aligned cleanly with grid height (84..206 = 122px)
    sx = 1020
    summary = f'''  <rect x="{sx}" y="84" width="154" height="122" rx="4" fill="{CARD}" stroke="{BORDER_ACCENT}" stroke-width="1"/>
  <text x="{sx+14}" y="108" fill="{CYAN}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10" letter-spacing="0.8">YEARLY RHYTHM</text>
  <text x="{sx+14}" y="148" fill="{WHITE}" font-family="'Segoe UI',Inter,Arial,sans-serif" font-size="30" font-weight="800">{data["total_contributions"]}</text>
  <text x="{sx+14}" y="168" fill="{MUTED}" font-family="'Segoe UI',Inter,Arial,sans-serif" font-size="11">contributions</text>
  <text x="{sx+14}" y="190" fill="{CYAN}" font-family="'Cascadia Mono',Consolas,monospace" font-size="10.5">{active_days} active days</text>'''

    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{pixel_frame(w, h, "CONTRIBUTION ACTIVITY", "52-week public contribution calendar", "LIVE CALENDAR")}
{labels}
  <g>
    {" ".join(rects)}
  </g>
{summary}
</svg>
'''


def build_recent_repos_markdown(data: dict) -> str:
    repos = data["recent_repos"][:4]
    if not repos:
        return "_No recent public repositories found._"
    lines = [
        "| Repository | Description | Stack | Updated |",
        "|:---|:---|:---|:---:|",
    ]
    for r in repos:
        name = r["name"]
        url = r["url"]
        desc = (r.get("description") or "Active repository").replace("|", "\\|").strip()
        if len(desc) > 88:
            desc = desc[:85].rstrip() + "..."
        lang = (r.get("primaryLanguage") or {}).get("name") or "—"
        pushed = r.get("pushedAt", "")[:10] or "—"
        stars = r.get("stargazerCount", 0)
        star_txt = f" · ★ {stars}" if stars else ""
        lines.append(f"| [**{name}**]({url}){star_txt} | {desc} | `{lang}` | `{pushed}` |")
    return "\n".join(lines)


def update_readme_auto_section(data: dict) -> None:
    if not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    start_marker = "<!-- AUTO-ACTIVITY:START -->"
    end_marker = "<!-- AUTO-ACTIVITY:END -->"
    if start_marker not in content or end_marker not in content:
        return

    table_md = build_recent_repos_markdown(data)
    replacement = f"{start_marker}\n{table_md}\n{end_marker}"
    updated = re.sub(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        replacement,
        content,
        flags=re.S,
    )
    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")


def main() -> None:
    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    data = None
    if token:
        try:
            data = fetch_via_graphql(token)
            print("Fetched live data via GitHub GraphQL API.")
        except Exception as exc:
            print(f"GraphQL fallback triggered: {exc}")

    if data is None:
        data = fetch_via_public_fallback(token)
        print("Fetched live data via public GitHub REST & calendar fallback.")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "github-stats.svg").write_text(build_stats_svg(data), encoding="utf-8")
    (ASSETS_DIR / "top-languages.svg").write_text(build_languages_svg(data), encoding="utf-8")
    (ASSETS_DIR / "contribution-activity.svg").write_text(build_activity_svg(data), encoding="utf-8")
    update_readme_auto_section(data)
    print(
        f"Updated assets & README: {data['public_repos']} repos, "
        f"{data['total_contributions']} contribs, "
        f"streak={data['current_streak']}d/{data['longest_streak']}d"
    )


if __name__ == "__main__":
    main()
