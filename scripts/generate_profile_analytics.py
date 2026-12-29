
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict
from math import sin, cos, pi

USERNAME = "Sanhita2006"
TOKEN = os.environ["GITHUB_TOKEN"]

OUTPUT = Path("assets/profile-analytics")
OUTPUT.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "User-Agent": "Sanhita-GitHub-Analytics"
}


def api(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read())


def graphql(query):
    data = json.dumps({"query": query}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=data,
        headers={**HEADERS, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request) as response:
        result = json.loads(response.read())

    if "errors" in result:
        raise RuntimeError(result["errors"])

    return result["data"]


def save_svg(filename, content):
    (OUTPUT / filename).write_text(content, encoding="utf-8")


def base_svg(title, width=700, height=320):
    return f'''<svg xmlns="http://www.w3.org/2000/svg"
    width="{width}" height="{height}" viewBox="0 0 {width} {height}">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#071c1b"/>
        <stop offset="100%" stop-color="#03100f"/>
      </linearGradient>
      <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#67f5dc"/>
        <stop offset="100%" stop-color="#079b85"/>
      </linearGradient>
    </defs>
    <rect x="2" y="2" width="696" height="316" rx="15"
      fill="url(#bg)" stroke="#42d9bd" stroke-width="1.4"/>
    <text x="24" y="35" fill="#55f5d0"
      font-family="monospace" font-size="19" font-weight="bold">
      &gt; {title}
    </text>
    <line x1="22" y1="52" x2="678" y2="52"
      stroke="#286d61" opacity=".8"/>
    '''


def fetch_data():
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=365)

    start_iso = start.strftime("%Y-%m-%dT00:00:00Z")
    end_iso = now.strftime("%Y-%m-%dT23:59:59Z")

    query = f'''
    query {{
      user(login: "{USERNAME}") {{
        contributionsCollection(
          from: "{start_iso}"
          to: "{end_iso}"
        ) {{
          totalCommitContributions
          totalIssueContributions
          totalPullRequestContributions
          totalPullRequestReviewContributions
          contributionCalendar {{
            totalContributions
            weeks {{
              contributionDays {{
                date
                contributionCount
              }}
            }}
          }}
        }}
      }}
    }}
    '''

    collection = graphql(query)["user"]["contributionsCollection"]

    days = []
    for week in collection["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            days.append({
                "date": day["date"],
                "count": day["contributionCount"]
            })

    repos = []
    page = 1

    while page <= 10:
        batch = api(
            f"https://api.github.com/users/{USERNAME}/repos"
            f"?type=owner&per_page=100&page={page}"
        )
        if not batch:
            break
        repos.extend(batch)
        page += 1

    repos = [
        r for r in repos
        if not r["fork"] and not r["archived"]
    ]

    languages = defaultdict(int)

    for repo in repos:
        if repo["size"] == 0:
            continue

        try:
            repo_languages = api(repo["languages_url"])
            for language, amount in repo_languages.items():
                languages[language] += amount
        except Exception as error:
            print("Language skipped:", repo["name"], error)

    return {
        "collection": collection,
        "days": days,
        "languages": languages,
        "repos": repos
    }


def make_isometric(days):
    width, height = 700, 320
    svg = base_svg("ISOMETRIC_CONTRIBUTIONS", width, height)

    values = [d["count"] for d in days[-364:]]
    values = [0] * max(0, 364 - len(values)) + values

    max_value = max(values, default=1) or 1
    peak = max(values, default=0)

    cell_w, cell_h = 9, 5
    origin_x, origin_y = 95, 105

    for i, value in enumerate(values):
        week = i // 7
        day = i % 7

        x = origin_x + week * 9 - day * 5
        y = origin_y + day * 10 + week * 3

        bar_height = 4 + (value / max_value) * 45

        p1 = (x, y)
        p2 = (x + cell_w, y - cell_h)
        p3 = (x + cell_w + 5, y)
        p4 = (x + 5, y + cell_h)

        top = f"{p1[0]},{p1[1]-bar_height} {p2[0]},{p2[1]-bar_height} {p3[0]},{p3[1]-bar_height} {p4[0]},{p4[1]-bar_height}"
        side = f"{p2[0]},{p2[1]-bar_height} {p3[0]},{p3[1]-bar_height} {p3[0]},{p3[1]} {p2[0]},{p2[1]}"
        front = f"{p1[0]},{p1[1]-bar_height} {p4[0]},{p4[1]-bar_height} {p4[0]},{p4[1]} {p1[0]},{p1[1]}"

        svg += f'<polygon points="{front}" fill="#087f70"/>'
        svg += f'<polygon points="{side}" fill="#075346"/>'
        svg += f'<polygon points="{top}" fill="#36e0b6"/>'

    svg += f'''
    <text x="24" y="290" fill="#9accc3"
      font-family="monospace" font-size="13">
      365-day contribution history | Peak day: {peak}
    </text>
    </svg>'''

    save_svg("isometric.svg", svg)


def make_monthly(days):
    monthly = defaultdict(int)

    for day in days:
        month = day["date"][:7]
        monthly[month] += day["count"]

    now = datetime.now(timezone.utc)
    months = []

    for i in range(11, -1, -1):
        date = now.replace(day=1) - timedelta(days=0)
        year = date.year
        month = date.month - i

        while month <= 0:
            month += 12
            year -= 1

        key = f"{year}-{month:02d}"
        months.append((key, monthly[key]))

    maximum = max((v for _, v in months), default=1) or 1
    svg = base_svg("MONTHLY_ACTIVITY")

    svg += '''
    <text x="25" y="80" fill="#a5d8d1"
      font-family="monospace" font-size="13">
      GitHub contribution activity per month
    </text>
    '''

    for i, (key, value) in enumerate(months):
        x = 35 + i * 54
        bar_h = value / maximum * 130

        svg += f'''
        <rect x="{x}" y="{240-bar_h}" width="30"
          height="{bar_h}" rx="4" fill="url(#bar)"/>
        <text x="{x+15}" y="{235-bar_h}" text-anchor="middle"
          fill="#e4fffa" font-size="11" font-family="monospace">
          {value}
        </text>
        <text x="{x+15}" y="265" text-anchor="middle"
          fill="#a5d8d1" font-size="11" font-family="monospace">
          {datetime.strptime(key, "%Y-%m").strftime("%b")}
        </text>
        '''

    svg += '</svg>'
    save_svg("monthly-activity.svg", svg)


def make_languages(languages, repos):
    total = sum(languages.values()) or 1
    sorted_languages = sorted(
        languages.items(), key=lambda x: x[1], reverse=True
    )[:6]

    colors = [
        "#42e6b8", "#53d7ef", "#a78bfa",
        "#f4d35e", "#ef85c2", "#91a7a9"
    ]

    svg = base_svg("LANGUAGE_DISTRIBUTION")

    svg += f'''
    <text x="25" y="80" fill="#a5d8d1"
      font-size="13" font-family="monospace">
      Repository language bytes / {len(repos)} repositories
    </text>
    '''

    cx, cy, radius = 145, 180, 75
    circumference = 2 * pi * radius
    offset = 0

    for i, (name, amount) in enumerate(sorted_languages):
        percentage = amount / total
        dash = percentage * circumference
        color = colors[i % len(colors)]

        svg += f'''
        <circle cx="{cx}" cy="{cy}" r="{radius}"
          fill="none" stroke="{color}" stroke-width="24"
          stroke-dasharray="{dash} {circumference-dash}"
          stroke-dashoffset="{-offset}"
          transform="rotate(-90 {cx} {cy})"/>
        '''

        offset += dash

        y = 120 + i * 29
        percent = percentage * 100

        svg += f'''
        <circle cx="285" cy="{y-5}" r="5" fill="{color}"/>
        <text x="302" y="{y}" fill="#e8fffa"
          font-family="monospace" font-size="14">{name}</text>
        <text x="655" y="{y}" text-anchor="end"
          fill="#e8fffa" font-family="monospace"
          font-size="14" font-weight="bold">{percent:.1f}%</text>
        '''

    svg += f'''
    <text x="145" y="185" text-anchor="middle"
      fill="#d5fff5" font-size="12" font-weight="bold"
      font-family="monospace">BYTES</text>
    <text x="25" y="295" fill="#9accc3"
      font-family="monospace" font-size="12">
      Owned public non-fork repositories
    </text>
    </svg>
    '''

    save_svg("language-distribution.svg", svg)


def make_engineering(collection):
    metrics = [
        ("Commits", collection["totalCommitContributions"]),
        ("Issues", collection["totalIssueContributions"]),
        ("PRs", collection["totalPullRequestContributions"]),
        ("Reviews", collection["totalPullRequestReviewContributions"])
    ]

    maximum = max((v for _, v in metrics), default=1) or 1

    svg = base_svg("ENGINEERING_ACTIVITY")

    svg += '''
    <text x="25" y="80" fill="#a5d8d1"
      font-family="monospace" font-size="13">
      GitHub engineering activity - trailing 365 days
    </text>
    '''

    cx, cy = 350, 190
    angles = [-pi/2, 0, pi/2, pi]

    for level in range(1, 5):
        radius = level * 35
        points = []

        for angle in angles:
            x = cx + radius * cos(angle)
            y = cy + radius * sin(angle)
            points.append(f"{x},{y}")

        svg += f'''
        <polygon points="{' '.join(points)}"
          fill="none" stroke="#286d61" stroke-width="1"/>
        '''

    points = []

    for i, (name, value) in enumerate(metrics):
        radius = (value / maximum) * 140
        x = cx + radius * cos(angles[i])
        y = cy + radius * sin(angles[i])
        points.append(f"{x},{y}")

        label_x = cx + 165 * cos(angles[i])
        label_y = cy + 165 * sin(angles[i])

        svg += f'''
        <text x="{label_x}" y="{label_y}"
          text-anchor="middle" fill="#e5fff9"
          font-size="13" font-family="monospace"
          font-weight="bold">{name}: {value}</text>
        '''

    svg += f'''
    <polygon points="{' '.join(points)}"
      fill="#3de2bf" fill-opacity=".25"
      stroke="#48e8d0" stroke-width="2"/>
    '''

    for point in points:
        x, y = map(float, point.split(","))
        svg += f'<circle cx="{x}" cy="{y}" r="4" fill="#67f5dc"/>'

    svg += '</svg>'
    save_svg("engineering-activity.svg", svg)


def main():
    print("Fetching GitHub profile data...")

    data = fetch_data()

    make_isometric(data["days"])
    make_monthly(data["days"])
    make_languages(data["languages"], data["repos"])
    make_engineering(data["collection"])

    print("All four dashboards generated successfully.")


if __name__ == "__main__":
    main()
