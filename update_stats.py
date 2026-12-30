"""Draws stats.svg from real GitHub data and skills.svg from skills.txt.

GitHub Actions runs it every day and after every push.
"""

import json
import os
import urllib.request
from html import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { contributionCount } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { name languages(first: 20) { edges { size node { name } } } }
    }
  }
}
"""
WEEKS = 26


def fetch(login, token):
    """Ask GitHub for contributions and languages."""
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"Bearer {token}", "User-Agent": login},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise RuntimeError(answer["errors"])
    return answer["data"]["user"]


def weekly_counts(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [sum(day["contributionCount"] for day in week["contributionDays"]) for week in weeks][-WEEKS:]


def top_languages(user, login, limit=4):
    """Return (name, percent) pairs. The profile repo itself is not counted."""
    sizes = {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"].lower() == login.lower():
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
    total = sum(sizes.values())
    ranked = sorted(sizes.items(), key=lambda item: item[1], reverse=True)
    return [(name, 100 * size / total) for name, size in ranked[:limit]]


def draw(weeks, languages):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 300" role="img" '
        f'aria-label="{sum(weeks)} contributions in the last {WEEKS} weeks, and most used languages">',
        "<style>text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:#f3e7cf}"
        ".s{fill:#9cc3c4}.b{transform-box:fill-box;transform-origin:bottom;animation:u .7s ease-out backwards}"
        ".h{transform-box:fill-box;transform-origin:left;animation:w .8s ease-out backwards}"
        "@keyframes u{from{transform:scaleY(0)}}@keyframes w{from{transform:scaleX(0)}}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
        '<rect width="840" height="300" rx="16" fill="#10292f"/>',
        f'<text x="44" y="78" font-size="46" font-weight="700">{sum(weeks)}</text>',
        f'<text class="s" x="44" y="108" font-size="19">contributions in {WEEKS} weeks</text>',
    ]
    top = max(weeks, default=0) or 1
    for i, count in enumerate(weeks):
        height = max(4, 120 * count / top)
        color = "#ff8f66" if count else "#2b4b52"
        parts.append(
            f'<rect class="b" style="animation-delay:{i * 0.03:.2f}s" x="{44 + i * 16}" '
            f'y="{256 - height:.1f}" width="11" height="{height:.1f}" rx="2" fill="{color}"/>'
        )
    parts.append('<text x="520" y="62" font-size="22" font-weight="700">Languages</text>')
    if not languages:
        parts.append('<text class="s" x="520" y="104" font-size="19">Filled by my next push</text>')
    for i, (name, percent) in enumerate(languages):
        y = 100 + i * 48
        parts.append(
            f'<text x="520" y="{y}" font-size="19">{escape(name)}</text>'
            f'<text class="s" x="796" y="{y}" font-size="19" text-anchor="end">{percent:.0f}%</text>'
            f'<rect x="520" y="{y + 10}" width="276" height="8" rx="4" fill="#2b4b52"/>'
            f'<rect class="h" x="520" y="{y + 10}" width="{max(8, 2.76 * percent):.1f}" height="8" rx="4" fill="#6fc7d6"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def read_skills(text):
    """Turn skills.txt into (group, [(skill, using_now), ...]) pairs."""
    groups = []
    for line in text.splitlines():
        if ":" not in line or line.startswith("#"):
            continue
        group, names = line.split(":", 1)
        skills = [name.strip() for name in names.split(",") if name.strip()]
        groups.append((group.strip(), [(name.rstrip("*"), name.endswith("*")) for name in skills]))
    return groups


def draw_skills(groups):
    body = []
    y = 104
    for group, skills in groups:
        body.append(f'<text class="s" x="44" y="{y + 26}" font-size="19">{escape(group)}</text>')
        x = 200
        for name, using_now in skills:
            width = 11.5 * len(name) + 30
            if x + width > 800:
                x, y = 200, y + 50
            kind = "on" if using_now else "off"
            body.append(
                f'<rect class="{kind}" x="{x}" y="{y}" width="{width}" height="38" rx="8"/>'
                f'<text class="t{kind}" x="{x + width / 2}" y="{y + 26}" font-size="19" text-anchor="middle">{escape(name)}</text>'
            )
            x += width + 12
        y += 60
    height = y + 16
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 {height}" role="img" aria-label="My skills">',
        "<style>text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:#f3e7cf}"
        ".s{fill:#9cc3c4}.on{fill:#f2c14e}.ton{fill:#10292f;font-weight:700}"
        ".off{fill:none;stroke:#5d8a90;stroke-width:2}</style>",
        f'<rect width="840" height="{height}" rx="16" fill="#10292f"/>',
        '<text x="44" y="62" font-size="26" font-weight="700">Skills</text>',
        '<rect class="on" x="484" y="45" width="20" height="20" rx="5"/><text x="514" y="62" font-size="18">using now</text>',
        '<rect class="off" x="650" y="46" width="18" height="18" rx="5"/><text x="680" y="62" font-size="18">up next</text>',
    ]
    return "\n".join(head + body + ["</svg>"]) + "\n"


if __name__ == "__main__":
    with open("skills.txt", encoding="utf-8") as file:
        groups = read_skills(file.read())
    with open("skills.svg", "w", encoding="utf-8") as file:
        file.write(draw_skills(groups))

    login = os.environ["GITHUB_REPOSITORY_OWNER"]
    user = fetch(login, os.environ["GITHUB_TOKEN"])
    with open("stats.svg", "w", encoding="utf-8") as file:
        file.write(draw(weekly_counts(user), top_languages(user, login)))
