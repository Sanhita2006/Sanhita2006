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

if not result.get("data") or not result["data"].get("user"):
    raise RuntimeError("GitHub user data could not be fetched.")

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


# ==========================================
# MONTHLY CONTRIBUTION DATA
# ==========================================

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

weekday_values = [weekdays[i] for i in range(7)]

weekday_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

os.makedirs("assets", exist_ok=True)


def write_svg(filename, content):
    with open(filename, "w", encoding="utf-8") as file:
        file.write(content)


# ==========================================
# 1. 3D ISOMETRIC CONTRIBUTION CALENDAR
# ==========================================

width, height = 1100, 450

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" rx="20" fill="#080d18"/>',

    '<text x="38" y="55" fill="#f0f6fc" font-size="32" font-weight="bold" font-family="Arial">A year of contributions</text>',

    '<defs>',

    '<linearGradient id="barFront" x1="0" y1="0" x2="1" y2="1">',
    '<stop offset="0%" stop-color="#39f59b"/>',
    '<stop offset="100%" stop-color="#08a85d"/>',
    '</linearGradient>',

    '<linearGradient id="barSide" x1="0" y1="0" x2="0" y2="1">',
    '<stop offset="0%" stop-color="#087c55"/>',
    '<stop offset="100%" stop-color="#04543e"/>',
    '</linearGradient>',

    '<linearGradient id="barTop" x1="0" y1="0" x2="1" y2="1">',
    '<stop offset="0%" stop-color="#a0ffbd"/>',
    '<stop offset="100%" stop-color="#20d982"/>',
    '</linearGradient>',

    '</defs>'
]

max_count = max(
    (d["contributionCount"] for d in days),
    default=1
)

max_count = max(max_count, 1)


# ==========================================
# GRID POSITION AND DIRECTION
# ==========================================

tile_w = 10
tile_h = 5

start_x = 65
start_y = 220

# IMPORTANT:
# Positive week_step_y makes the calendar
# slope DOWNWARD towards the RIGHT.
# This creates the direction shown in
# your reference image.

week_step_x = 17
week_step_y = 2.2

day_step_x = 10
day_step_y = 7.5


# ==========================================
# DRAW FLOOR TILES
# ==========================================

for wi, week in enumerate(calendar["weeks"]):

    for di, day in enumerate(week["contributionDays"]):

        x = start_x + wi * week_step_x + di * day_step_x
        y = start_y + wi * week_step_y + di * day_step_y

        svg.append(
            f'<polygon points="'
            f'{x},{y} '
            f'{x+tile_w},{y-tile_h} '
            f'{x+tile_w*2},{y} '
            f'{x+tile_w},{y+tile_h}'
            f'" fill="#142b36" '
            f'stroke="#1b3943" stroke-width="0.7"/>'
        )


# ==========================================
# DRAW 3D CONTRIBUTION BARS
# ==========================================

for wi, week in enumerate(calendar["weeks"]):

    for di, day in enumerate(week["contributionDays"]):

        count = day["contributionCount"]

        if count == 0:
            continue

        x = start_x + wi * week_step_x + di * day_step_x
        y = start_y + wi * week_step_y + di * day_step_y

        bar_height = max(6, (count / max_count) * 125)

        top_y = y - bar_height

        intensity = count / max_count

        if intensity < 0.25:
            front = "#087f50"
            side = "#045b42"
            top = "#20c879"

        elif intensity < 0.50:
            front = "#0ba968"
            side = "#08734e"
            top = "#38e995"

        elif intensity < 0.75:
            front = "#12c879"
            side = "#07885b"
            top = "#69f5aa"

        else:
            front = "#20dc88"
            side = "#0b9660"
            top = "#a0ffbd"

        # Front face
        svg.append(
            f'<polygon points="'
            f'{x},{top_y} '
            f'{x+tile_w},{top_y+tile_h} '
            f'{x+tile_w},{y+tile_h} '
            f'{x},{y}'
            f'" fill="{front}"/>'
        )

        # Right face
        svg.append(
            f'<polygon points="'
            f'{x+tile_w},{top_y+tile_h} '
            f'{x+tile_w*2},{top_y} '
            f'{x+tile_w*2},{y} '
            f'{x+tile_w},{y+tile_h}'
            f'" fill="{side}"/>'
        )

        # Top face
        svg.append(
            f'<polygon points="'
            f'{x},{top_y} '
            f'{x+tile_w},{top_y-tile_h} '
            f'{x+tile_w*2},{top_y} '
            f'{x+tile_w},{top_y+tile_h}'
            f'" fill="{top}"/>'
        )


# ==========================================
# PIXEL ART CAT DECORATION
# ==========================================

cat_x = 925
cat_y = 100
pixel = 9

cat_pixels = [
    (1,0),(2,0),(3,0),(5,0),(6,0),(7,0),
    (0,1),(1,1),(3,1),(5,1),(7,1),(8,1),
    (0,2),(1,2),(2,2),(3,2),(4,2),(5,2),(6,2),(7,2),(8,2),
    (0,3),(2,3),(3,3),(5,3),(6,3),(8,3),
    (1,4),(2,4),(3,4),(4,4),(5,4),(6,4),(7,4),
    (2,5),(3,5),(5,5),(6,5),
    (1,6),(2,6),(6,6),(7,6)
]

for px, py in cat_pixels:

    svg.append(
        f'<rect x="{cat_x + px*pixel}" '
        f'y="{cat_y + py*pixel}" '
        f'width="{pixel}" height="{pixel}" '
        f'rx="1" fill="#b77aff"/>'
    )

# Cat eyes
svg.append(
    f'<rect x="{cat_x+2*pixel}" y="{cat_y+2*pixel}" '
    f'width="5" height="5" fill="#ffd166"/>'
)

svg.append(
    f'<rect x="{cat_x+6*pixel}" y="{cat_y+2*pixel}" '
    f'width="5" height="5" fill="#ffd166"/>'
)


# ==========================================
# DECORATIVE STARS
# ==========================================

svg.append(
    '<path d="M1040 85 l5 10 10 5 -10 5 -5 10 -5 -10 -10 -5 10 -5 Z" fill="#ffbd4a"/>'
)

svg.append(
    '<path d="M895 145 l4 7 7 4 -7 4 -4 7 -4 -7 -7 -4 7 -4 Z" fill="#ec70c5"/>'
)


# ==========================================
# PEAK CONTRIBUTION COUNT
# ==========================================

svg.append(
    f'<text x="38" y="415" fill="#c9d1d9" '
    f'font-size="20" font-family="Arial">'
    f'Peak day · {max_count}</text>'
)

svg.append("</svg>")

write_svg(
    "assets/contribution-3d.svg",
    "\n".join(svg)
)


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
        f'<rect x="{x}" y="20" width="{panel_width}" '
        f'height="{panel_height}" rx="12" fill="#0d1422"/>'
    )

    svg.append(
        f'<text x="{x+22}" y="57" fill="#f0f6fc" '
        f'font-size="23" font-weight="bold">'
        f'{escape(title)}</text>'
    )

    svg.append(
        f'<text x="{x+22}" y="91" fill="#aebdcc" '
        f'font-size="15">{escape(subtitle)}</text>'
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
            f'<rect x="{bx:.1f}" '
            f'y="{base-bar_height:.1f}" '
            f'width="{bar_width:.1f}" '
            f'height="{bar_height:.1f}" '
            f'rx="5" fill="{colors[i % len(colors)]}"/>'
        )

        svg.append(
            f'<text x="{bx+bar_width/2:.1f}" '
            f'y="{base-bar_height-9:.1f}" '
            f'text-anchor="middle" fill="#e6edf3" '
            f'font-size="14">{value}</text>'
        )

        svg.append(
            f'<text x="{bx+bar_width/2:.1f}" y="310" '
            f'text-anchor="middle" fill="#c9d1d9" '
            f'font-size="14">{escape(label)}</text>'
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
    [
        "#19dcb0",
        "#13c9dc",
        "#43c7f2",
        "#729bff",
        "#a17cff",
        "#d45df0",
        "#38ef91"
    ]
)

svg.append("</svg>")

write_svg(
    "assets/activity-breakdown.svg",
    "\n".join(svg)
)


# ==========================================
# FINISHED
# ==========================================

print("Profile statistics generated successfully!")
print("Total contributions:", calendar["totalContributions"])
print("Peak day:", max_count)
print("Generated: assets/contribution-3d.svg")
print("Generated: assets/activity-breakdown.svg")
