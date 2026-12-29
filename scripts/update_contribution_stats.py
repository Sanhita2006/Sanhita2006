
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from html import escape

USERNAME = "Sanhita2006"
TOKEN = os.environ["GITHUB_TOKEN"]

today = datetime.now(timezone.utc).date()
start = today - timedelta(days=364)

query = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
          }
        }
      }
    }
  }
}
"""

payload = {
    "query": query,
    "variables": {
        "login": USERNAME,
        "from": start.isoformat() + "T00:00:00Z",
        "to": today.isoformat() + "T23:59:59Z"
    }
}

request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode(),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    }
)

with urllib.request.urlopen(request) as response:
    result = json.loads(response.read())

if result.get("errors"):
    raise RuntimeError(result["errors"])

calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

days = [
    day
    for week in calendar["weeks"]
    for day in week["contributionDays"]
]

months = defaultdict(int)
weekdays = defaultdict(int)

for day in days:
    date = datetime.strptime(day["date"], "%Y-%m-%d").date()
    count = day["contributionCount"]

    months[(date.year, date.month)] += count
    weekdays[day["weekday"]] += count

# Keep the latest 12 calendar months
month_keys = []
year, month = today.year, today.month

for _ in range(12):
    month_keys.append((year, month))
    month -= 1
    if month == 0:
        month = 12
        year -= 1

month_keys.reverse()

month_values = [months[key] for key in month_keys]
month_labels = [
    datetime(key[0], key[1], 1).strftime("%b")
    for key in month_keys
]

weekday_values = [
    weekdays[i] for i in range(7)
]

weekday_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

os.makedirs("assets", exist_ok=True)


def write_svg(filename, content):
    with open(filename, "w", encoding="utf-8") as file:
        file.write(content)


# ==========================================
# 1. 3D ISOMETRIC CONTRIBUTION CALENDAR
# ==========================================

width, height = 1100, 390

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" rx="18" fill="#080d18"/>',
    '<text x="38" y="48" fill="#f0f6fc" font-size="30" font-weight="bold">A year of contributions</text>'
]

max_count = max((d["contributionCount"] for d in days), default=1)
max_count = max(max_count, 1)

# Isometric grid
for wi, week in enumerate(calendar["weeks"]):
    for di, day in enumerate(week["contributionDays"]):
        count = day["contributionCount"]

        x = 55 + wi * 18 + di * 13
        y = 225 - wi * 2.2 + di * 11

        # Floor tile
        svg.append(
            f'<polygon points="{x},{y} {x+10},{y+5} {x+10},{y+12} {x},{y+7}" fill="#142332"/>'
        )

        if count == 0:
            continue

        bar_height = max(5, (count / max_count) * 125)

        bottom = y
        top = y - bar_height

        colors = ["#087f50", "#10a968", "#19c878", "#39e58d"]
        color = colors[min(3, int(count / max_count * 4))]

        # Front face
        svg.append(
            f'<polygon points="{x},{top} {x+10},{top+5} {x+10},{bottom+5} {x},{bottom}" fill="{color}"/>'
        )

        # Right face
        svg.append(
            f'<polygon points="{x+10},{top+5} {x+18},{top+1} {x+18},{bottom+1} {x+10},{bottom+5}" fill="#087c55"/>'
        )

        # Top face
        svg.append(
            f'<polygon points="{x},{top} {x+8},{top-4} {x+18},{top+1} {x+10},{top+5}" fill="#55f2a4"/>'
        )

svg.append(
    f'<text x="38" y="355" fill="#c9d1d9" font-size="20">Peak day : {max_count}</text>'
)

svg.append("</svg>")

write_svg("assets/contribution-3d.svg", "\n".join(svg))


# ==========================================
# 2. MONTHLY + WEEKDAY ACTIVITY DASHBOARD
# ==========================================

width, height = 1100, 390

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" rx="18" fill="#080d18"/>'
]


def draw_panel(x, title, subtitle, labels, values, colors):
    panel_width = 510
    panel_height = 340

    svg.append(
        f'<rect x="{x}" y="20" width="{panel_width}" height="{panel_height}" rx="12" fill="#0d1422"/>'
    )

    svg.append(
        f'<text x="{x+22}" y="57" fill="#f0f6fc" font-size="23" font-weight="bold">{escape(title)}</text>'
    )

    svg.append(
        f'<text x="{x+22}" y="91" fill="#aebdcc" font-size="15">{escape(subtitle)}</text>'
    )

    max_value = max(values, default=1)
    max_value = max(max_value, 1)

    left = x + 25
    base = 285
    available_width = 460
    slot = available_width / len(values)
    bar_width = min(35, slot * 0.58)

    for i, (label, value) in enumerate(zip(labels, values)):
        bx = left + i * slot + (slot - bar_width) / 2
        bar_height = (value / max_value) * 145

        svg.append(
            f'<rect x="{bx:.1f}" y="{base-bar_height:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" rx="5" fill="{colors[i % len(colors)]}"/>'
        )

        svg.append(
            f'<text x="{bx+bar_width/2:.1f}" y="{base-bar_height-9:.1f}" text-anchor="middle" fill="#e6edf3" font-size="14">{value}</text>'
        )

        svg.append(
            f'<text x="{bx+bar_width/2:.1f}" y="310" text-anchor="middle" fill="#c9d1d9" font-size="14">{escape(label)}</text>'
        )


draw_panel(
    25,
    "Monthly activity",
    "Contributions per month",
    month_labels,
    month_values,
    ["#36f28c"]
)

draw_panel(
    565,
    "Contributions by weekday",
    "Your coding activity throughout the week",
    weekday_labels,
    weekday_values,
    ["#19dcb0", "#13c9dc", "#43c7f2", "#729bff", "#a17cff", "#d45df0", "#38ef91"]
)

svg.append("</svg>")

write_svg("assets/activity-breakdown.svg", "\n".join(svg))

print("Profile statistics generated successfully!")
print("Total contributions:", calendar["totalContributions"])
print("Peak day:", max_count)
