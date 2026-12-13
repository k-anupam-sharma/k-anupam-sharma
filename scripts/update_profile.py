#!/usr/bin/env python3
"""
Auto-updates GitHub profile pixel-art SVG cards for @k-anupam-sharma
using live GitHub data (GraphQL with token, or public REST/HTML fallback).
Zero external Python dependencies required.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import os
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "k-anupam-sharma")
DEFAULT_CREATED_AT = "2024-09-05T15:43:20Z"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

# Exact palette matched to profile-banner.gif
BG = "#0C182E"
PANEL = "#112642"
BORDER = "#2C4461"
BORDER_PILL = "#3E7291"
BORDER_CYAN = "#56B2C8"
DIVIDER = "#384862"
CYAN = "#84D6E6"
CYAN_BRIGHT = "#B4F2FF"
CYAN_MID = "#4FB3CF"
CYAN_DIM = "#2D7EA3"
CYAN_DEEP = "#1D4B6E"
WHITE = "#FFFFFF"
TEXT = "#E8F2FC"
MUTED = "#9AAAC2"

HEAT_COLORS = [PANEL, CYAN_DEEP, CYAN_DIM, CYAN_MID, CYAN]

# Exact 5x7 pixel bitmap font matching profile-banner.gif
FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "01010", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ".": ["00", "00", "00", "00", "00", "11", "11"],
    ",": ["00", "00", "00", "00", "01", "01", "10"],
    "-": ["000", "000", "000", "111", "000", "000", "000"],
    ":": ["0", "1", "0", "0", "0", "1", "0"],
    "%": ["11001", "11010", "00100", "00100", "01011", "10011", "00000"],
    "+": ["000", "010", "010", "111", "010", "010", "000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "&": ["01100", "10010", "10100", "01000", "10101", "10010", "01101"],
    "*": ["000", "101", "010", "111", "010", "101", "000"],
    "·": ["00", "00", "00", "11", "11", "00", "00"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
}


def measure_px(text: str, scale: int, gap: int | None = None) -> int:
    if gap is None:
        gap = scale
    t = text.upper()
    total = 0
    for i, ch in enumerate(t):
        g = FONT_5X7.get(ch, FONT_5X7[" "])
        total += len(g[0]) * scale
        if i < len(t) - 1:
            total += gap
    return total


def _glyph_cmds(x: int, y: int, ch: str, scale: int) -> tuple[int, list[str]]:
    g = FONT_5X7.get(ch, FONT_5X7[" "])
    gw = len(g[0])
    cmds: list[str] = []
    for r, row in enumerate(g):
        py = y + r * scale
        c = 0
        while c < gw:
            if row[c] == "1":
                run = 1
                while c + run < gw and row[c + run] == "1":
                    run += 1
                px = x + c * scale
                cmds.append(f"M{px} {py}h{run * scale}v{scale}h-{run * scale}z")
                c += run
            else:
                c += 1
    return gw, cmds


def svg_px_text(
    x: int,
    y: int,
    text: str,
    scale: int,
    fill: str,
    gap: int | None = None,
    cls: str = "",
) -> str:
    if gap is None:
        gap = scale
    t = text.upper()
    cx = x
    cmds: list[str] = []
    for i, ch in enumerate(t):
        gw, c_cmds = _glyph_cmds(cx, y, ch, scale)
        cmds.extend(c_cmds)
        cx += gw * scale + (gap if i < len(t) - 1 else 0)
    if not cmds:
        return ""
    cls_attr = f' class="{cls}"' if cls else ""
    return f'  <path{cls_attr} d="{"".join(cmds)}" fill="{fill}"/>'


def svg_px_wave(
    x: int,
    y: int,
    text: str,
    scale: int,
    fill: str,
    gap: int | None = None,
    buckets: int = 4,
    cls_prefix: str = "tw",
) -> str:
    """Emit text partitioned left-to-right into discrete CSS classes for stepped pixel sweep animations."""
    if gap is None:
        gap = scale
    t = text.upper()
    n = max(1, len(t))
    cx = x
    groups: list[list[str]] = [[] for _ in range(buckets)]
    for i, ch in enumerate(t):
        gw, c_cmds = _glyph_cmds(cx, y, ch, scale)
        b_idx = min(buckets - 1, (i * buckets) // n)
        groups[b_idx].extend(c_cmds)
        cx += gw * scale + (gap if i < len(t) - 1 else 0)
    out = []
    for b_idx, cmds in enumerate(groups):
        if cmds:
            out.append(f'  <path class="{cls_prefix} {cls_prefix}{b_idx}" d="{"".join(cmds)}" fill="{fill}"/>')
    return "\n".join(out)


def compute_account_age(created_iso: str, today: dt.date | None = None) -> str:
    """Compute exact calendar years, months, and days since account creation (IST)."""
    if today is None:
        today = dt.datetime.now(IST).date()
    created_dt = dt.datetime.fromisoformat(created_iso.replace("Z", "+00:00")).astimezone(IST).date()
    if today < created_dt:
        return "0 YEARS, 0 MONTHS, 0 DAYS"

    years = today.year - created_dt.year
    months = today.month - created_dt.month
    days = today.day - created_dt.day

    if days < 0:
        prev_month = today.month - 1 if today.month > 1 else 12
        prev_year = today.year if today.month > 1 else today.year - 1
        days += calendar.monthrange(prev_year, prev_month)[1]
        months -= 1

    if months < 0:
        months += 12
        years -= 1

    y_lbl = "YEAR" if years == 1 else "YEARS"
    m_lbl = "MONTH" if months == 1 else "MONTHS"
    d_lbl = "DAY" if days == 1 else "DAYS"
    return f"{years} {y_lbl}, {months} {m_lbl}, {days} {d_lbl}"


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
    if not days:
        return 0, 0, "NO ACTIVITY", "NONE YET"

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
            return "NONE"
        ds = dt.date.fromisoformat(s).strftime("%b %d").upper()
        de = dt.date.fromisoformat(e).strftime("%b %d").upper()
        return ds if ds == de else f"{ds}-{de}"

    return (
        current_streak,
        longest,
        fmt_range(curr_start, curr_end) if current_streak > 0 else "IDLE",
        fmt_range(longest_start, longest_end) if longest > 0 else "NONE",
    )


def fetch_via_graphql(token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            stargazerCount
            languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
        allPublicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) {
          totalCount
        }
        contributionsCollection {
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
        "created_at": u.get("createdAt") or DEFAULT_CREATED_AT,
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
    }


def fetch_via_public_fallback(token: str | None = None) -> dict:
    user = json.loads(http_get(f"https://api.github.com/users/{USERNAME}", token))
    repos: list[dict] = []
    page = 1
    while True:
        batch = json.loads(http_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}&sort=pushed", token))
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    non_forks = [r for r in repos if not r.get("fork")]
    total_stars = sum(r.get("stargazers_count", 0) for r in non_forks)

    lang_bytes: dict[str, int] = {}
    for r in non_forks:
        try:
            langs = json.loads(http_get(r["languages_url"], token))
            for k, v in langs.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            if r.get("language"):
                lang_bytes[r["language"]] = lang_bytes.get(r["language"], 0) + 1

    contrib_html = http_get(f"https://github.com/users/{USERNAME}/contributions", accept="text/html")
    heading = re.findall(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", contrib_html)
    total_contribs = int(heading[0].replace(",", "")) if heading else 0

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
    cur_s, long_s, cur_rng, long_rng = compute_streaks([(d, c) for d, c, _ in day_list])

    weeks: list[list[tuple[str, int, int]]] = []
    cur_week: list[tuple[str, int, int]] = []
    for d_str, cnt, lvl in day_list:
        wd = dt.date.fromisoformat(d_str).weekday()
        if wd == 6 and cur_week:
            weeks.append(cur_week)
            cur_week = []
        cur_week.append((d_str, cnt, lvl))
    if cur_week:
        weeks.append(cur_week)

    return {
        "created_at": user.get("created_at") or DEFAULT_CREATED_AT,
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
    }


def pixel_card_shell(w: int, h: int, title: str, badge: str) -> str:
    badge_w = measure_px(badge, scale=2, gap=2) + 32
    bx = w - 24 - badge_w
    by = 18
    bh = 26
    title_end_x = 24 + measure_px(title, scale=3, gap=3) + 9
    spark_x1 = bx - 54
    spark_x2 = bx - 28
    return "\n".join([
        """  <style>
    @keyframes pxSweepWhite {
      0%, 100% { fill: #FFFFFF; }
      5% { fill: #84D6E6; }
      10% { fill: #B4F2FF; }
      15% { fill: #84D6E6; }
      20% { fill: #FFFFFF; }
    }
    @keyframes pxSweepCyan {
      0%, 100% { fill: #84D6E6; }
      8% { fill: #B4F2FF; }
      16% { fill: #FFFFFF; }
      24% { fill: #84D6E6; }
    }
    @keyframes pxBlink {
      0%, 49% { opacity: 1; }
      50%, 100% { opacity: 0; }
    }
    @keyframes pxSpark {
      0%, 100% { opacity: 0; }
      15% { opacity: 0.65; }
      30% { opacity: 1; }
      45% { opacity: 0.55; }
      60% { opacity: 0; }
    }
    @keyframes hudCorner {
      0%, 100% { stroke: #84D6E6; }
      33% { stroke: #4FB3CF; }
      66% { stroke: #B4F2FF; }
    }
    @keyframes statBoxHi {
      0%, 100% { stroke: #3E7291; }
      12% { stroke: #84D6E6; }
      22% { stroke: #B4F2FF; }
      30% { stroke: #3E7291; }
    }
    @keyframes statNumHi {
      0%, 100% { opacity: 1; }
      12% { fill: #B4F2FF; }
      22% { fill: #FFFFFF; }
    }
    @keyframes langBlockHi {
      0%, 100% { opacity: 1; }
      10% { fill: #B4F2FF; }
      20% { fill: #FFFFFF; }
      30% { opacity: 1; }
    }
    @keyframes heatTwinkle {
      0%, 100% { opacity: 1; }
      25% { opacity: 0.62; }
      50% { opacity: 1; }
      75% { opacity: 0.80; }
    }
    .tw { animation: pxSweepWhite 3.8s steps(10, end) infinite; }
    .tw0 { animation-delay: 0s; }
    .tw1 { animation-delay: 0.08s; }
    .tw2 { animation-delay: 0.16s; }
    .tw3 { animation-delay: 0.24s; }
    .tw4 { animation-delay: 0.32s; }
    .tw5 { animation-delay: 0.40s; }
    .cw { animation: pxSweepCyan 4.2s steps(10, end) infinite; }
    .cw0 { animation-delay: 0.1s; }
    .cw1 { animation-delay: 0.18s; }
    .cw2 { animation-delay: 0.26s; }
    .cw3 { animation-delay: 0.34s; }
    .cw4 { animation-delay: 0.42s; }
    .cw5 { animation-delay: 0.50s; }
    .px-cursor { animation: pxBlink 1.0s steps(1, end) infinite; }
    .px-dot { animation: pxBlink 1.2s steps(1, end) infinite; }
    .px-spark0 { animation: pxSpark 3.0s steps(6, end) infinite; }
    .px-spark1 { animation: pxSpark 3.0s steps(6, end) infinite 1.4s; }
    .hud-corners { animation: hudCorner 3.2s steps(6, end) infinite; }
    .badge-text { animation: pxSweepCyan 3.6s steps(8, end) infinite 0.8s; }
    .sb { animation: statBoxHi 6.4s steps(8, end) infinite; }
    .sv { animation: statNumHi 6.4s steps(8, end) infinite; }
    .s0 { animation-delay: 0s; }
    .s1 { animation-delay: 1.6s; }
    .s2 { animation-delay: 3.2s; }
    .s3 { animation-delay: 4.8s; }
    .lb { animation: langBlockHi 3.4s steps(8, end) infinite; }
    .hm0 { animation: heatTwinkle 3.2s steps(6, end) infinite 0s; }
    .hm1 { animation: heatTwinkle 3.2s steps(6, end) infinite 0.8s; }
    .hm2 { animation: heatTwinkle 3.2s steps(6, end) infinite 1.6s; }
    .hm3 { animation: heatTwinkle 3.2s steps(6, end) infinite 2.4s; }
  </style>""",
        f'  <rect width="{w}" height="{h}" fill="{BG}"/>',
        f'  <rect x="1" y="1" width="{w-2}" height="{h-2}" fill="none" stroke="{BORDER}" stroke-width="2"/>',
        f'  <path class="hud-corners" d="M1 14V1H14M{w-14} 1H{w-1}V14M{w-1} {h-14}V{h-1}H{w-14}M14 {h-1}H1V{h-14}" stroke="{CYAN}" stroke-width="2" stroke-linecap="square"/>',
        svg_px_wave(24, 21, title, scale=3, fill=WHITE, gap=3, buckets=6, cls_prefix="tw"),
        f'  <rect class="px-cursor" x="{title_end_x}" y="21" width="9" height="21" fill="{CYAN}"/>',
        f'  <path class="px-spark0" d="M{spark_x1-2} 28h6v2h-6zM{spark_x1} 26h2v6h-2z" fill="{CYAN}"/>',
        f'  <path class="px-spark1" d="M{spark_x2-2} 36h6v2h-6zM{spark_x2} 34h2v6h-2z" fill="{CYAN_BRIGHT}"/>',
        f'  <rect x="{bx}" y="{by}" width="{badge_w}" height="{bh}" fill="{PANEL}" stroke="{BORDER_CYAN}" stroke-width="2"/>',
        f'  <rect class="px-dot" x="{bx + 9}" y="{by + 11}" width="4" height="4" fill="{CYAN}"/>',
        svg_px_text(bx + 20, by + 6, badge, scale=2, fill=CYAN, gap=2, cls="badge-text"),
        f'  <rect x="24" y="56" width="{w-48}" height="2" fill="{DIVIDER}"/>',
    ])


def build_stats_svg(data: dict) -> str:
    w, h = 600, 260
    items = [
        (str(data["total_contributions"]), "CONTRIBUTIONS", "LAST 12 MONTHS", CYAN),
        (str(data["public_repos"]), "PUBLIC REPOS", f"{data['original_repos']} ORIGINAL", WHITE),
        (f"{data['longest_streak']}D", "LONGEST STREAK", data["longest_range"], CYAN),
        (f"{data['current_streak']}D", "CURRENT STREAK", f"{data['followers']} FOLLOWERS", WHITE),
    ]

    box_w = 270
    box_h = 60
    gap_x = 12
    gap_y = 10
    start_x = 24
    start_y = 72

    parts = [pixel_card_shell(w, h, "GITHUB STATS", "AUTO SYNC")]
    for idx, (val, title_lbl, sub_lbl, val_col) in enumerate(items):
        col_i = idx % 2
        row_i = idx // 2
        bx = start_x + col_i * (box_w + gap_x)
        by = start_y + row_i * (box_h + gap_y)

        num_scale = 3 if len(val) >= 4 else 4
        num_gap = num_scale
        num_w = measure_px(val, scale=num_scale, gap=num_gap)
        ny = by + (box_h - 7 * num_scale) // 2

        parts.append(f'  <rect class="sb s{idx}" x="{bx}" y="{by}" width="{box_w}" height="{box_h}" fill="{PANEL}" stroke="{BORDER_PILL}" stroke-width="2"/>')
        parts.append(svg_px_text(bx + 14, ny, val, scale=num_scale, fill=val_col, gap=num_gap, cls=f"sv s{idx}"))

        rx = bx + 14 + max(num_w, 54) + 14
        lbl_gap = 1 if measure_px(title_lbl, 2, 2) > (bx + box_w - 8 - rx) else 2
        sub_gap = 1 if measure_px(sub_lbl, 2, 2) > (bx + box_w - 8 - rx) else 2
        parts.append(svg_px_text(rx, by + 12, title_lbl, scale=2, fill=TEXT, gap=lbl_gap))
        parts.append(svg_px_text(rx, by + 34, sub_lbl, scale=2, fill=MUTED, gap=sub_gap))

    # Account Age footer pill (updated automatically every day!)
    age_str = compute_account_age(data.get("created_at", DEFAULT_CREATED_AT))
    prefix = "ACCOUNT AGE: "
    fy = 212
    fh = 30
    parts.append(f'  <rect x="24" y="{fy}" width="552" height="{fh}" fill="{PANEL}" stroke="{BORDER_CYAN}" stroke-width="2"/>')
    gap_f = 1 if measure_px(prefix + age_str, 2, 2) > 528 else 2
    tot_w = measure_px(prefix + age_str, 2, gap_f)
    fx = 24 + (552 - tot_w) // 2
    pw = measure_px(prefix, 2, gap_f)
    parts.append(svg_px_text(fx, fy + 8, prefix, scale=2, fill=TEXT, gap=gap_f))
    parts.append(svg_px_wave(fx + pw + gap_f, fy + 8, age_str, scale=2, fill=CYAN, gap=gap_f, buckets=6, cls_prefix="cw"))

    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{chr(10).join(parts)}
</svg>
'''


def build_languages_svg(data: dict) -> str:
    w, h = 600, 260
    ignore = {"CSS", "Dockerfile", "Makefile", "Batchfile", "Shell"}
    filtered = [(k, v) for k, v in data["lang_bytes"].items() if k not in ignore and v > 0]
    if not filtered:
        filtered = list(data["lang_bytes"].items())
    filtered.sort(key=lambda x: -x[1])
    top = filtered[:5]
    total_b = sum(v for _, v in top) or 1

    bar_colors = [CYAN, "#5EC2DA", "#3FA6C5", CYAN_DIM, MUTED]
    parts = [pixel_card_shell(w, h, "TOP LANGUAGES", "CODE BYTES")]

    track_x = 166
    track_w = 326
    block_step = 10
    block_w = 8
    total_blocks = 32

    for idx, (lang, bcount) in enumerate(top):
        pct = (bcount / total_b) * 100.0
        ry = 72 + idx * 26
        filled_blocks = max(1, int(round((pct / 100.0) * total_blocks)))
        col = bar_colors[idx % len(bar_colors)]

        parts.append(svg_px_text(24, ry + 3, lang.upper(), scale=2, fill=TEXT, gap=2))
        parts.append(f'  <rect x="{track_x}" y="{ry}" width="{track_w}" height="20" fill="{PANEL}" stroke="{BORDER_PILL}" stroke-width="2"/>')

        seg_zones: list[list[str]] = [[] for _ in range(8)]
        for b in range(filled_blocks):
            sx = track_x + 4 + b * block_step
            z = min(7, (b * 8) // total_blocks)
            seg_zones[z].append(f"M{sx} {ry + 4}h{block_w}v12h-{block_w}z")
        for z, cmds in enumerate(seg_zones):
            if cmds:
                delay_s = idx * 0.16 + z * 0.07
                parts.append(f'  <path class="lb" style="animation-delay:{delay_s:.2f}s" d="{"".join(cmds)}" fill="{col}"/>')

        pct_str = f"{pct:.1f}%"
        pw = measure_px(pct_str, scale=2, gap=2)
        parts.append(svg_px_text(w - 24 - pw, ry + 3, pct_str, scale=2, fill=CYAN if idx == 0 else MUTED, gap=2))

    # Matching footer pill for visual symmetry with GITHUB STATS card
    top3 = " · ".join(lang.upper() for lang, _ in top[:3])
    prefix = "CORE: "
    fy = 212
    fh = 30
    parts.append(f'  <rect x="24" y="{fy}" width="552" height="{fh}" fill="{PANEL}" stroke="{BORDER_PILL}" stroke-width="2"/>')
    gap_f = 1 if measure_px(prefix + top3, 2, 2) > 528 else 2
    tot_w = measure_px(prefix + top3, 2, gap_f)
    fx = 24 + (552 - tot_w) // 2
    pw = measure_px(prefix, 2, gap_f)
    parts.append(svg_px_text(fx, fy + 8, prefix, scale=2, fill=MUTED, gap=gap_f))
    parts.append(svg_px_text(fx + pw + gap_f, fy + 8, top3, scale=2, fill=TEXT, gap=gap_f))

    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{chr(10).join(parts)}
</svg>
'''


def build_activity_svg(data: dict) -> str:
    w, h = 1200, 224
    weeks = data["weeks"][-52:]
    cell_sz = 14
    cell_gap = 4
    step = cell_sz + cell_gap
    grid_x = 76
    grid_y = 76

    parts = [pixel_card_shell(w, h, "CONTRIBUTION ACTIVITY", "52 WEEKS")]
    parts.append(svg_px_text(24, grid_y + 1 * step, "MON", scale=2, fill=MUTED, gap=2))
    parts.append(svg_px_text(24, grid_y + 3 * step, "WED", scale=2, fill=MUTED, gap=2))
    parts.append(svg_px_text(24, grid_y + 5 * step, "FRI", scale=2, fill=MUTED, gap=2))

    level_cmds: list[list[str]] = [[] for _ in range(5)]
    active_twinkles: list[list[list[str]]] = [[[] for _ in range(4)] for _ in range(5)]
    active_days = 0
    for wi, wk in enumerate(weeks):
        x = grid_x + wi * step
        for d_str, cnt, lvl in wk:
            if cnt > 0:
                active_days += 1
            wd = dt.date.fromisoformat(d_str).weekday()
            row_sun0 = (wd + 1) % 7
            y = grid_y + row_sun0 * step
            c_idx = min(4, max(0, lvl))
            cmd = f"M{x} {y}h{cell_sz}v{cell_sz}h-{cell_sz}z"
            if c_idx == 0:
                level_cmds[0].append(cmd)
            else:
                b_idx = (wi + row_sun0) % 4
                active_twinkles[c_idx][b_idx].append(cmd)

    if level_cmds[0]:
        parts.append(f'  <path d="{"".join(level_cmds[0])}" fill="{HEAT_COLORS[0]}"/>')
    for c_idx in range(1, 5):
        for b_idx in range(4):
            cmds = active_twinkles[c_idx][b_idx]
            if cmds:
                parts.append(f'  <path class="hm{b_idx}" d="{"".join(cmds)}" fill="{HEAT_COLORS[c_idx]}"/>')

    sx = 1022
    sw = 154
    parts.append(f'  <rect x="{sx}" y="76" width="{sw}" height="122" fill="{PANEL}" stroke="{BORDER_CYAN}" stroke-width="2"/>')
    parts.append(svg_px_text(sx + 14, 90, "YEARLY", scale=2, fill=CYAN, gap=2))
    parts.append(f'  <rect class="px-dot" x="{sx + sw - 18}" y="94" width="4" height="4" fill="{CYAN}"/>')
    c_str = str(data["total_contributions"])
    c_scale = 4 if len(c_str) >= 4 else 5
    parts.append(svg_px_wave(sx + 14, 114, c_str, scale=c_scale, fill=WHITE, gap=c_scale, buckets=3, cls_prefix="tw"))
    parts.append(svg_px_text(sx + 14, 158, "CONTRIBS", scale=2, fill=MUTED, gap=2))
    parts.append(svg_px_text(sx + 14, 176, f"{active_days} DAYS", scale=2, fill=CYAN, gap=2))

    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">
{chr(10).join(parts)}
</svg>
'''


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
    print(
        f"Updated assets: {data['public_repos']} repos, "
        f"{data['total_contributions']} contribs, "
        f"age={compute_account_age(data['created_at'])}"
    )


if __name__ == "__main__":
    main()
