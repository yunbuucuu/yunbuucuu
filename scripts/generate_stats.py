#!/usr/bin/env python3
"""Generate dark & light Monochrome Ink & Chalk GitHub stats SVGs.

Uses only Python 3 standard library so GitHub Actions requires zero pip installs.
Fetches live public data via GitHub GraphQL API using GITHUB_TOKEN (or optional
STATS_TOKEN if the user later configures a PAT for private contributions).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
      }
    }
    repositoriesContributedTo(
      first: 1
      contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
    ) {
      totalCount
    }
    pullRequests(first: 1) {
      totalCount
    }
    issues(first: 1) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""


def fetch_graphql_stats(username: str, token: str) -> dict:
    payload = json.dumps(
        {"query": GRAPHQL_QUERY, "variables": {"login": username}}
    ).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "yunbuucuu-profile-stats-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    if "errors" in raw and raw["errors"]:
        raise RuntimeError(f"GitHub GraphQL error: {raw['errors']}")

    user = raw.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user '{username}' not found.")

    repos_nodes = user["repositories"]["nodes"] or []
    total_stars = sum(int(node.get("stargazerCount", 0)) for node in repos_nodes)
    public_repos = int(user["repositories"]["totalCount"])
    contributed_repos = int(user["repositoriesContributedTo"]["totalCount"])

    cc = user["contributionsCollection"]
    commits = int(cc["totalCommitContributions"]) + int(
        cc.get("restrictedContributionsCount", 0)
    )
    prs = int(user["pullRequests"]["totalCount"])
    issues = int(user["issues"]["totalCount"])
    calendar = cc["contributionCalendar"]
    total_contributions = int(calendar["totalContributions"])

    weeks = calendar.get("weeks", [])
    weekly_counts = [
        sum(int(day.get("contributionCount", 0)) for day in w.get("contributionDays", []))
        for w in weeks[-12:]
    ]
    while len(weekly_counts) < 12:
        weekly_counts.insert(0, 0)

    return {
        "login": user.get("login") or username,
        "display_name": user.get("name") or user.get("login") or username,
        "stars": total_stars,
        "commits": commits,
        "prs": prs,
        "issues": issues,
        "repos": max(contributed_repos, public_repos),
        "total_contributions": total_contributions,
        "weekly_counts": weekly_counts,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def fetch_public_rest_fallback(username: str) -> dict:
    """Best-effort unauthenticated fallback for local dry-run previews."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "yunbuucuu-profile-stats-generator",
    }
    req_user = urllib.request.Request(
        f"https://api.github.com/users/{username}", headers=headers
    )
    with urllib.request.urlopen(req_user, timeout=15) as resp:
        u = json.loads(resp.read().decode("utf-8"))

    req_repos = urllib.request.Request(
        f"https://api.github.com/users/{username}/repos?per_page=100&type=owner",
        headers=headers,
    )
    with urllib.request.urlopen(req_repos, timeout=15) as resp:
        repos = json.loads(resp.read().decode("utf-8"))

    stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))
    return {
        "login": u.get("login") or username,
        "display_name": u.get("name") or u.get("login") or username,
        "stars": stars,
        "commits": 0,
        "prs": 0,
        "issues": 0,
        "repos": int(u.get("public_repos", len(repos))),
        "total_contributions": 0,
        "weekly_counts": [0, 1, 0, 2, 1, 3, 2, 1, 4, 2, 3, 5],
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def format_number(n: int) -> str:
    if n >= 10000:
        return f"{n / 1000:.1f}k"
    return f"{n:,}"


def render_svg(stats: dict, theme: str) -> str:
    is_dark = theme == "dark"

    if is_dark:
        bg_start = "#181818"
        bg_end = "#111111"
        panel_bg = "#0D0D0D"
        panel_stroke = "#333333"
        outer_stroke = "#FFFFFF"
        outer_opacity = "0.82"
        inner_dash = "#FFFFFF"
        inner_dash_opacity = "0.24"
        title_color = "#FFFFFF"
        text_color = "#E5E5E5"
        muted_color = "#9A9A9A"
        icon_color = "#FFFFFF"
        divider_color = "#3A3A3A"
        bar_fill = "#D4D4D4"
        bar_peak = "#FFFFFF"
        bar_empty = "#2A2A2A"
        tag_bg = "#FFFFFF"
        tag_text = "#0A0A0A"
        grain_slope = "0.08"
        grain_blend = "screen"
        doodle_color = "#FFFFFF"
        doodle_opacity = "0.10"
        shadow_color = "#000000"
    else:
        bg_start = "#F0F0F0"
        bg_end = "#E4E4E4"
        panel_bg = "#FFFFFF"
        panel_stroke = "#1A1A1A"
        outer_stroke = "#0A0A0A"
        outer_opacity = "0.95"
        inner_dash = "#0A0A0A"
        inner_dash_opacity = "0.28"
        title_color = "#0A0A0A"
        text_color = "#1F1F1F"
        muted_color = "#525252"
        icon_color = "#0A0A0A"
        divider_color = "#BDBDBD"
        bar_fill = "#404040"
        bar_peak = "#0A0A0A"
        bar_empty = "#D4D4D4"
        tag_bg = "#0A0A0A"
        tag_text = "#FFFFFF"
        grain_slope = "0.10"
        grain_blend = "multiply"
        doodle_color = "#0A0A0A"
        doodle_opacity = "0.08"
        shadow_color = "#FFFFFF"

    suffix = "dark" if is_dark else "light"
    login_esc = escape(stats["login"])
    updated_esc = escape(stats["updated_date"])
    total_contrib_str = format_number(stats["total_contributions"])

    # Left 5 classic metrics with clean 16x16 monochrome vector icon paths
    rows = [
        (
            "获标星总数",
            format_number(stats["stars"]),
            "M8 1.4l2.02 4.1 4.53.66-3.28 3.2.77 4.5L8 11.73l-4.04 2.13.77-4.5-3.28-3.2 4.53-.66L8 1.4z",
        ),
        (
            "近一年提交",
            format_number(stats["commits"]),
            "M8 4.2a3.8 3.8 0 1 0 0 7.6 3.8 3.8 0 0 0 0-7.6zm0 1.8a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM1 7.2h3.2v1.6H1V7.2zm10.8 0H15v1.6h-3.2V7.2z",
        ),
        (
            "发起 PR 总数",
            format_number(stats["prs"]),
            "M4.2 2.2a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm0 8.8a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm7.6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM3.4 6v5h1.6V6H3.4zm8.4-1.6H9.6l1.4-1.4-1.1-1.1-3.3 3.3 3.3 3.3 1.1-1.1-1.4-1.4h1.4v4.2h1.6V5.2a.8.8 0 0 0-.8-.8z",
        ),
        (
            "提出 Issue 总数",
            format_number(stats["issues"]),
            "M8 1.4a6.6 6.6 0 1 0 0 13.2A6.6 6.6 0 0 0 8 1.4zm0 1.6a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm-.8 2.2h1.6v3.6H7.2V5.2zm0 4.6h1.6v1.6H7.2V9.8z",
        ),
        (
            "参与仓库数",
            format_number(stats["repos"]),
            "M2.6 2h10.8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H2.6a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zm.8 1.6v8.8h9.2V3.6H3.4zm1.6 1.8h6v1.4H5V5.4zm0 2.8h6v1.4H5V8.2z",
        ),
    ]

    row_svg_parts = []
    start_y = 84
    row_step = 30
    for idx, (label, value, icon_path) in enumerate(rows):
        y = start_y + idx * row_step
        row_svg_parts.append(
            f"""    <g transform="translate(36, {y})">
      <g transform="translate(0, -13)" fill="{icon_color}">
        <path d="{icon_path}"/>
      </g>
      <text x="26" y="0" class="label" fill="{text_color}">{escape(label)}</text>
      <line x1="158" y1="-4" x2="318" y2="-4" stroke="{divider_color}" stroke-width="1" stroke-dasharray="2 4" opacity="0.7"/>
      <text x="394" y="0" text-anchor="end" class="num" fill="{title_color}">{escape(value)}</text>
    </g>"""
        )
    rows_svg = "\n".join(row_svg_parts)

    # Right 12-week hand-drawn monochrome bar chart
    weekly = stats["weekly_counts"][-12:]
    max_val = max(weekly) if any(weekly) else 1
    chart_x = 505
    chart_base_y = 192
    chart_max_h = 56
    bar_w = 18
    bar_gap = 10

    bar_svg_parts = []
    for i, count in enumerate(weekly):
        bx = chart_x + i * (bar_w + bar_gap)
        if count <= 0:
            bh = 4
            by = chart_base_y - bh
            bar_svg_parts.append(
                f'      <rect x="{bx}" y="{by}" width="{bar_w}" height="{bh}" rx="1.5" fill="{bar_empty}"/>'
            )
        else:
            bh = max(10, round((count / max_val) * chart_max_h))
            by = chart_base_y - bh
            is_peak = count == max_val and max_val > 0
            fill = bar_peak if is_peak else bar_fill
            bar_svg_parts.append(
                f'      <rect x="{bx}" y="{by}" width="{bar_w}" height="{bh}" rx="1.5" fill="{fill}" filter="url(#sketch-{suffix})"/>'
            )
            if is_peak:
                bar_svg_parts.append(
                    f'      <rect x="{bx - 2}" y="{by - 2}" width="{bar_w + 4}" height="{bh + 4}" rx="2" fill="none" stroke="{outer_stroke}" stroke-width="1" stroke-dasharray="4 2" opacity="0.65"/>'
                )
    bars_svg = "\n".join(bar_svg_parts)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 236" width="880" height="236" role="img" aria-label="{login_esc} GitHub Stats ({theme})">
  <defs>
    <linearGradient id="bg-{suffix}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg_start}"/>
      <stop offset="100%" stop-color="{bg_end}"/>
    </linearGradient>

    <filter id="grain-{suffix}" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="3" stitchTiles="stitch" result="n"/>
      <feColorMatrix type="saturate" values="0" in="n" result="g"/>
      <feComponentTransfer in="g" result="s">
        <feFuncA type="linear" slope="{grain_slope}"/>
      </feComponentTransfer>
      <feBlend mode="{grain_blend}" in="s" in2="SourceGraphic"/>
    </filter>

    <filter id="sketch-{suffix}" x="-6%" y="-6%" width="112%" height="112%">
      <feTurbulence type="fractalNoise" baseFrequency="0.06" numOctaves="2" seed="19" result="t"/>
      <feDisplacementMap in="SourceGraphic" in2="t" scale="1.2" xChannelSelector="R" yChannelSelector="G"/>
    </filter>

    <clipPath id="clip-{suffix}">
      <rect x="2" y="2" width="876" height="232" rx="6"/>
    </clipPath>
  </defs>

  <style>
    .title {{
      font-family: 'PingFang SC', 'Microsoft YaHei', 'Segoe UI', -apple-system, sans-serif;
      font-size: 19px;
      font-weight: 800;
      letter-spacing: 0.8px;
    }}
    .label {{
      font-family: 'PingFang SC', 'Microsoft YaHei', 'Segoe UI', sans-serif;
      font-size: 14px;
      font-weight: 500;
      letter-spacing: 0.4px;
    }}
    .num {{
      font-family: 'JetBrains Mono', 'Cascadia Code', 'Fira Code', Consolas, monospace;
      font-size: 15px;
      font-weight: 700;
    }}
    .big-num {{
      font-family: 'Segoe UI', 'Arial Black', 'JetBrains Mono', sans-serif;
      font-size: 42px;
      font-weight: 900;
      letter-spacing: -0.5px;
    }}
    .mono {{
      font-family: 'JetBrains Mono', 'Cascadia Code', Consolas, monospace;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.8px;
    }}
  </style>

  <g clip-path="url(#clip-{suffix})">
    <!-- Textured monochrome base -->
    <rect width="880" height="236" fill="url(#bg-{suffix})" filter="url(#grain-{suffix})"/>

    <!-- Subtle zine chalk/ink background marks -->
    <g stroke="{doodle_color}" fill="none" opacity="{doodle_opacity}" stroke-linecap="round">
      <path d="M 18 214 L 54 206 M 24 222 L 48 216" stroke-width="1.8"/>
      <path d="M 822 18 L 856 32 M 854 18 L 824 32" stroke-width="1.8"/>
      <path d="M 448 24 L 464 16 L 456 34" stroke-width="1.6"/>
      <path d="M 796 218 Q 824 206 854 218" stroke-width="1.6"/>
    </g>

    <!-- Header bar -->
    <g transform="translate(36, 38)">
      <text x="0" y="0" class="title" fill="{title_color}">@{login_esc} 的 GitHub 统计</text>
      <path d="M 0 10 L 236 8 M 4 14 L 198 13" stroke="{outer_stroke}" stroke-width="1.6" stroke-linecap="round" opacity="0.72"/>
    </g>

    <!-- Top-right monochrome LIVE ACTIONS stamp -->
    <g transform="translate(698, 20)">
      <rect x="0" y="0" width="148" height="22" rx="2" fill="{tag_bg}"/>
      <text x="74" y="15" text-anchor="middle" class="mono" fill="{tag_text}">AUTO · {updated_esc}</text>
    </g>

    <!-- Left 5 Core Stats Rows -->
{rows_svg}

    <!-- Vertical sketchy divider between Left & Right panels -->
    <path d="M 466 54 L 464 212" stroke="{divider_color}" stroke-width="1.5" stroke-dasharray="8 5" stroke-linecap="round"/>

    <!-- Right Panel: Total Contributions & 12-Week Hand-Drawn Activity Bar Chart -->
    <g>
      <rect x="490" y="54" width="356" height="158" rx="4" fill="{panel_bg}" stroke="{panel_stroke}" stroke-width="1.4" opacity="0.92"/>
      <rect x="494" y="58" width="348" height="150" rx="2" fill="none" stroke="{inner_dash}" stroke-width="0.8" stroke-opacity="{inner_dash_opacity}" stroke-dasharray="10 5"/>

      <!-- Big Total Contributions Header -->
      <text x="508" y="80" class="mono" fill="{muted_color}">近一年总贡献 // CONTRIBUTIONS</text>
      <text x="510" y="122" class="big-num" fill="{shadow_color}" opacity="0.35">{total_contrib_str}</text>
      <text x="508" y="120" class="big-num" fill="{title_color}">{total_contrib_str}</text>
      <text x="832" y="116" text-anchor="end" class="mono" fill="{muted_color}">LAST 12 WEEKS</text>

      <!-- Baseline & Bars -->
      <line x1="506" y1="193" x2="836" y2="193" stroke="{outer_stroke}" stroke-width="1.6" stroke-linecap="round" opacity="0.75"/>
{bars_svg}
      <text x="508" y="205" class="mono" fill="{muted_color}">-12W</text>
      <text x="670" y="205" text-anchor="middle" class="mono" fill="{muted_color}">WEEKLY ACTIVITY</text>
      <text x="834" y="205" text-anchor="end" class="mono" fill="{muted_color}">NOW</text>
    </g>
  </g>

  <!-- Double sketchy ink/chalk outer border matching hero banner -->
  <rect x="2" y="2" width="876" height="232" rx="6" fill="none" stroke="{outer_stroke}" stroke-width="2" stroke-opacity="{outer_opacity}"/>
  <rect x="6" y="6" width="868" height="224" rx="4" fill="none" stroke="{inner_dash}" stroke-width="0.9" stroke-opacity="{inner_dash_opacity}" stroke-dasharray="16 6 36 8"/>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate monochrome dark & light GitHub stats SVGs."
    )
    parser.add_argument(
        "--user",
        default=os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "yunbuucuu",
        help="GitHub username",
    )
    parser.add_argument(
        "--out-dir",
        default=os.environ.get("OUT_DIR", "dist"),
        help="Output directory for generated SVGs",
    )
    parser.add_argument(
        "--allow-fallback",
        action="store_true",
        help="Allow unauthenticated REST fallback when no token is provided (local preview only)",
    )
    args = parser.parse_args()

    token = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if token:
        stats = fetch_graphql_stats(args.user, token)
    elif args.allow_fallback:
        print("No token found; using public REST fallback for local preview.", file=sys.stderr)
        stats = fetch_public_rest_fallback(args.user)
    else:
        print("ERROR: GITHUB_TOKEN (or STATS_TOKEN) environment variable is required.", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme, filename in (
        ("dark", "github-stats-dark.svg"),
        ("light", "github-stats-light.svg"),
    ):
        svg_text = render_svg(stats, theme)
        target = out_dir / filename
        target.write_text(svg_text, encoding="utf-8")
        print(f"Generated {target} ({len(svg_text)} bytes)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
