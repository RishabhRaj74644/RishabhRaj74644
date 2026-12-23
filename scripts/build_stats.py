"""Draw the analytics cards in assets/ from public GitHub data.

Standard library only. If GitHub is unreachable or its markup changes, this exits
with an error before writing anything, so the README keeps the last good cards.
"""
import datetime as dt
import json
import math
import os
import re
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

USER = "RishabhRaj74644"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
W = 846
BG, LINE, INK, MUTED, ACCENT = "#0a0f0d", "#1c2a22", "#e9f3ec", "#8fa398", "#39d353"
LEVELS = ["#151d19", "#0e4429", "#006d32", "#26a641", "#39d353"]
# Checked for colour-blind separation in this order; anything past four becomes "Other".
SERIES, OTHER = ["#1fa845", "#3987e5", "#c98500", "#d55181"], "#5b6b62"
ACHIEVEMENTS = [
    ("quickdraw", "Quickdraw", "🤠"),
    ("yolo", "YOLO", "🎲"),
    ("pull-shark", "Pull Shark", "🦈"),
    ("pair-extraordinaire", "Pair Extraordinaire", "🤝"),
    ("galaxy-brain", "Galaxy Brain", "🧠"),
    ("starstruck", "Starstruck", "🌟"),
]
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,Ubuntu,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"


def get(url):
    headers = {"User-Agent": "profile-readme"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode("utf-8")


def api(path):
    return json.loads(get("https://api.github.com/" + path))


def calendar(query=""):
    """Return {date: (count, level)} from a public contribution calendar."""
    page = get(f"https://github.com/users/{USER}/contributions{query}")
    cells = {}
    for tag in re.findall(r"<td\b[^>]*data-date=[^>]*>", page):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        cells[a["id"]] = (dt.date.fromisoformat(a["data-date"]), int(a["data-level"]))
    days = {}
    for cell, text in re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', page):
        if cell in cells:
            n = re.match(r"\s*([\d,]+) contribution", text)
            date, level = cells[cell]
            days[date] = (int(n[1].replace(",", "")) if n else 0, level)
    if len(days) < 300:
        raise SystemExit("Could not read the contribution calendar; cards left unchanged.")
    return days


def streaks(days, today):
    """Return the (first, last) day of the current and longest streaks, or None."""
    runs, day = [], min(days)
    while day <= today:
        if days.get(day, (0,))[0]:
            if runs and runs[-1][1] == day - dt.timedelta(1):
                runs[-1] = (runs[-1][0], day)
            else:
                runs.append((day, day))
        day += dt.timedelta(1)
    # Today still counts as open: a streak only ends after a full empty day.
    current = runs[-1] if runs and runs[-1][1] >= today - dt.timedelta(1) else None
    return current, max(runs, key=lambda r: r[1] - r[0], default=None)


def earned_achievements():
    try:
        page = get(f"https://github.com/{USER}?tab=achievements")
    except urllib.error.HTTPError as e:
        if e.code == 404:  # GitHub has no achievements page until the first one is earned.
            return set()
        raise
    return set(re.findall(r'data-achievement-slug="([^"]+)"', page))


def text(x, y, s, size=12, fill=MUTED, anchor="start", weight=400, font=SANS):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" font-family="{font}">{escape(str(s))}</text>')


def card(height, label, body, title=None):
    head = text(24, 32, title, 14, ACCENT, font=MONO) if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" '
            f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="12" fill="{BG}" stroke="{LINE}"/>'
            f"{head}{body}</svg>\n")


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def span(run):
    if not run:
        return "none yet"
    first, last = (f"{d:%b} {d.day}" for d in run)
    return first if first == last else f"{first} - {last}"


def length(run):
    return (run[1] - run[0]).days + 1 if run else 0


def smooth(points):
    """A curve with flat tangents at each point, so it never dips below zero."""
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        mid = (x0 + x1) / 2
        d += f"C{mid:.1f} {y0:.1f} {mid:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    return d


def area(points, base):
    d = smooth(points)
    return (f'<path d="{d}V{base}H{points[0][0]:.1f}Z" fill="{ACCENT}" fill-opacity=".16"/>'
            f'<path d="{d}" fill="none" stroke="{ACCENT}" stroke-width="2"/>')


def scale(peak):
    tick = max(1, -(-peak // 4))
    return tick, tick * max(2, -(-peak // tick))


def streak_card(total, since, current, longest):
    body = "".join(f'<path d="M{x} 34V166" stroke="{LINE}"/>' for x in (282, 564))
    for x, value, label, note in ((141, f"{total:,}", "Total contributions", f"{since:%b} {since.day}, {since.year} - today"),
                                  (705, plural(length(longest), "day"), "Longest streak", span(longest))):
        body += (text(x, 88, value, 34, INK, "middle", 700) + text(x, 118, label, 14, ACCENT, "middle", 600)
                 + text(x, 142, note, 12, MUTED, "middle"))
    body += (f'<circle cx="423" cy="76" r="40" fill="none" stroke="{ACCENT}" stroke-width="5"/>'
             f'<circle cx="423" cy="36" r="14" fill="{BG}"/>'
             f'<path transform="translate(412 22)" fill="{ACCENT}" d="M12 0c1 5 8 8 8 15a8.5 8.5 0 0 1-17 0c0-3 1.5-5 3-7 .5 2 1.5 3 2.500 3C8 7 9 3 12 0z"/>'
             + text(423, 87, length(current), 32, INK, "middle", 700)
             + text(423, 142, "Current streak", 14, ACCENT, "middle", 600)
             + text(423, 164, span(current), 12, MUTED, "middle"))
    return card(196, f"{total:,} total contributions, current streak {plural(length(current), 'day')}, "
                     f"longest streak {plural(length(longest), 'day')}", body)


def overview_card(name, joined, facts, year):
    body = text(28, 44, name, 20, ACCENT, weight=600)
    for i, (value, label) in enumerate(facts):
        y = 80 + i * 28
        body += (f'<circle cx="33" cy="{y - 5}" r="4" fill="{ACCENT}"/>'
                 f'<text x="48" y="{y}" font-size="14" fill="{MUTED}" font-family="{SANS}">'
                 f'<tspan fill="{INK}" font-weight="700">{escape(value)}</tspan> {escape(label)}</text>')
    months = {}
    for day, (n, _) in year.items():
        months[day.replace(day=1)] = months.get(day.replace(day=1), 0) + n
    months = sorted(months.items())
    left, right, top, base = 380, W - 60, 66, 168
    tick, ceiling = scale(max(n for _, n in months))
    points = [(left + (right - left) * i / (len(months) - 1), base - (base - top) * n / ceiling)
              for i, (_, n) in enumerate(months)]
    body += text(right, 40, "contributions per month", 12, MUTED, "end")
    for v in range(0, ceiling + 1, tick):
        y = base - (base - top) * v / ceiling
        body += f'<path d="M{left} {y:.1f}H{right}" stroke="{LINE}"/>' + text(right + 12, y + 4, v)
    body += area(points, base)
    for i in range(0, len(months), 2):
        body += text(points[i][0], base + 22, f"{months[i][0]:%b}", 12, MUTED, "middle")
    return card(210, f"{name}, joined GitHub {joined}: " + ", ".join(f"{v} {l}" for v, l in facts), body)


def activity_card(year, today):
    days = [today - dt.timedelta(i) for i in range(30, -1, -1)]
    counts = [year.get(d, (0,))[0] for d in days]
    left, right, top, base = 52, W - 28, 62, 212
    tick, ceiling = scale(max(counts))
    points = [(left + (right - left) * i / 30, base - (base - top) * n / ceiling) for i, n in enumerate(counts)]
    body = ""
    for v in range(0, ceiling + 1, tick):
        y = base - (base - top) * v / ceiling
        body += f'<path d="M{left} {y:.1f}H{right}" stroke="{LINE}"/>' + text(left - 12, y + 4, v, 12, MUTED, "end")
    body += area(points, base)
    for (x, y), day, n in zip(points, days, counts):
        body += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{ACCENT}" stroke="{BG}" stroke-width="2">'
                 f"<title>{plural(n, 'contribution')} on {day}</title></circle>" + text(x, base + 22, day.day, 12, MUTED, "middle"))
    period = f"{days[0]:%b} {days[0].day} - {today:%b} {today.day}"
    body += text(W - 28, 32, period, 12, MUTED, "end")
    return card(250, f"{plural(sum(counts), 'contribution')} in the last 31 days", body, "contributions per day")


def heatmap_card(year):
    first = min(year)
    first -= dt.timedelta((first.weekday() + 1) % 7)
    left, top, pitch, body, month = 58, 66, 14.3, "", None
    for day in sorted(year):
        n, level = year[day]
        col, row = divmod((day - first).days, 7)
        x, y = left + col * pitch, top + row * pitch
        if row == 0:
            if day.month != month and month is not None and col < 52:
                body += text(x, top - 10, f"{day:%b}")
            month = day.month
        body += (f'<rect x="{x:.1f}" y="{y:.1f}" width="12" height="12" rx="3" fill="{LEVELS[level]}">'
                 f"<title>{plural(n, 'contribution')} on {day}</title></rect>")
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body += text(left - 10, top + row * pitch + 10, name, anchor="end")
    y = top + 7 * pitch + 12
    body += text(W - 28 - 116, y + 10, "Less", anchor="end") + text(W - 28, y + 10, "More", anchor="end")
    for i, color in enumerate(LEVELS):
        body += f'<rect x="{W - 136 + i * 14.3:.1f}" y="{y:.1f}" width="12" height="12" rx="3" fill="{color}"/>'
    total = sum(n for n, _ in year.values())
    label = f"{plural(total, 'contribution')} in the last year"
    return card(204, label, body, label)


def donut(x, title, values, colors):
    """One ring with its legend, drawn in a panel starting at x."""
    total, other = sum(values.values()), sum(n for k, n in values.items() if k not in colors)
    rows = [(k, values[k], c) for k, c in colors.items() if values.get(k)]
    rows.sort(key=lambda row: -row[1])
    if other:
        rows.append(("Other", other, OTHER))
    r, body, start = 48, text(x + 24, 38, title, 15, ACCENT, weight=600), 0
    ring = 2 * math.pi * r
    for i, (name, n, color) in enumerate(rows):
        share = n / total
        gap = 2 if len(rows) > 1 else 0
        body += (f'<circle cx="{x + 332}" cy="100" r="{r}" fill="none" stroke="{color}" stroke-width="22" '
                 f'stroke-dasharray="{max(1, share * ring - gap):.2f} {ring:.2f}" stroke-dashoffset="{-start * ring:.2f}" '
                 f'transform="rotate(-90 {x + 332} 100)"/>')
        start += share
        y = 72 + i * 24
        pct = "<0.1%" if share < .001 else f"{share:.1%}"
        body += (f'<rect x="{x + 24}" y="{y - 11}" width="12" height="12" rx="3" fill="{color}"/>'
                 + text(x + 44, y, name, 13, INK) + text(x + 228, y, pct, 13, MUTED, "end"))
    return body


def languages_card(by_repo, by_size):
    names = sorted(by_size, key=lambda k: -by_size[k])[:len(SERIES)]
    colors = dict(zip(names, SERIES))
    body = (f'<path d="M{W // 2} 24V172" stroke="{LINE}"/>' + donut(0, "Top languages by repo", by_repo, colors)
            + donut(W // 2, "Top languages by code size", by_size, colors))
    return card(196, "Top languages: " + ", ".join(names), body)


def achievements_card(earned):
    step, body = (W - 48) / len(ACHIEVEMENTS), ""
    for i, (slug, name, icon) in enumerate(ACHIEVEMENTS):
        x, got = 24 + step * (i + .5), slug in earned
        body += (f'<circle cx="{x:.1f}" cy="88" r="32" fill="{LEVELS[1] if got else LEVELS[0]}" '
                 f'stroke="{ACCENT if got else LINE}" stroke-width="2"/>'
                 f'<text x="{x:.1f}" y="98" font-size="28" text-anchor="middle" opacity="{1 if got else .35}">{icon}</text>'
                 + text(x, 144, name, 12, INK if got else MUTED, "middle", 600)
                 + text(x, 162, "earned" if got else "locked", 12, ACCENT if got else MUTED, "middle"))
    count = sum(slug in earned for slug, _, _ in ACHIEVEMENTS)
    label = f"{count} of {len(ACHIEVEMENTS)} achievements earned"
    return card(184, label, body, label)


def main():
    user = api(f"users/{USER}")
    repos = api(f"users/{USER}/repos?per_page=100&type=owner")
    by_repo, by_size = {}, {}
    for repo in repos:
        if not repo["fork"]:
            sizes = api(f"repos/{repo['full_name']}/languages")
            for name, n in sizes.items():
                by_size[name] = by_size.get(name, 0) + n
            if sizes:
                main_language = max(sizes, key=sizes.get)
                by_repo[main_language] = by_repo.get(main_language, 0) + 1

    year = calendar()
    today = max(year)
    joined = dt.date.fromisoformat(user["created_at"][:10])
    days = {}
    for y in range(joined.year, today.year + 1):
        days.update(calendar(f"?from={y}-01-01&to={y}-12-31"))
    days.update(year)
    days = {d: v for d, v in days.items() if d <= today}
    total = sum(n for n, _ in days.values())
    current, longest = streaks(days, today)

    cards = {
        "streak.svg": streak_card(total, joined, current, longest),
        "overview.svg": overview_card(user["name"] or USER, f"{joined:%b %Y}", [
            (f"{user['public_repos']:,}", "public repos"),
            (f"{sum(r['stargazers_count'] for r in repos):,}", "stars earned"),
            (f"{sum(n for n, _ in year.values()):,}", "contributions in the last year"),
            (f"{joined:%b %Y}", "joined GitHub"),
        ], year),
        "activity.svg": activity_card(year, today),
        "heatmap.svg": heatmap_card(year),
        "achievements.svg": achievements_card(earned_achievements()),
    }
    if by_size:
        cards["languages.svg"] = languages_card(by_repo, by_size)
    for name, svg in cards.items():
        (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
