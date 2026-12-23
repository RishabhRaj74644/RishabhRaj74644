"""Draw the analytics cards in assets/ from public GitHub data.

Standard library only. If GitHub is unreachable or its markup changes, this exits
with an error before writing anything, so the README keeps the last good cards.
"""
import datetime as dt
import json
import os
import re
import urllib.request
from html import escape
from pathlib import Path

USER = "RishabhRaj74644"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
W = 846
BG, LINE, INK, MUTED, ACCENT = "#07090d", "#1b2430", "#e8edf4", "#8b98a9", "#64b5f6"
LEVELS = ["#141a23", "#17406b", "#2564a8", "#3f8fe0", "#9accff"]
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
    longest = run = 0
    day = min(days)
    while day <= today:
        run = run + 1 if days.get(day, (0,))[0] else 0
        longest = max(longest, run)
        day += dt.timedelta(1)
    # Today still counts as open: a streak only ends after a full empty day.
    day = today if days[today][0] else today - dt.timedelta(1)
    current = 0
    while days.get(day, (0,))[0]:
        current += 1
        day -= dt.timedelta(1)
    return current, longest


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


def stats_card(items):
    step, body = W / len(items), ""
    for i, (value, label) in enumerate(items):
        x = step * (i + .5)
        if i:
            body += f'<path d="M{step * i:.1f} 28V88" stroke="{LINE}"/>'
        body += text(x, 60, value, 32, INK, "middle", 700) + text(x, 86, label, 13, MUTED, "middle")
    return card(116, ", ".join(f"{label}: {value}" for value, label in items), body)


def activity_card(year):
    weeks = {}
    for day, (n, _) in year.items():
        sunday = day - dt.timedelta((day.weekday() + 1) % 7)
        weeks[sunday] = weeks.get(sunday, 0) + n
    weeks = sorted(weeks.items())
    left, right, top, base = 48, W - 28, 58, 186
    peak = max(n for _, n in weeks)
    tick = max(1, -(-peak // 4))
    ceiling = tick * max(2, -(-peak // tick))
    xs = [left + (right - left) * i / (len(weeks) - 1) for i in range(len(weeks))]
    ys = [base - (base - top) * n / ceiling for _, n in weeks]
    body = ""
    for v in range(0, ceiling + 1, tick):
        y = base - (base - top) * v / ceiling
        body += f'<path d="M{left} {y:.1f}H{right}" stroke="{LINE}"/>' + text(left - 10, y + 4, v, 12, MUTED, "end")
    month = None
    for x, (day, _) in zip(xs, weeks):
        if day.month != month and month is not None and x < right - 12:
            body += text(x, base + 22, f"{day:%b}", 12, MUTED, "middle")
        month = day.month
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in zip(xs, ys))
    body += (f'<path d="{line}V{base}H{left}Z" fill="{ACCENT}" fill-opacity=".14"/>'
             f'<path d="{line}" fill="none" stroke="{ACCENT}" stroke-width="2" stroke-linejoin="round"/>')
    if peak:
        i = max(range(len(weeks)), key=lambda k: weeks[k][1])
        anchor = "end" if xs[i] > right - 60 else "start" if xs[i] < left + 60 else "middle"
        body += (f'<circle cx="{xs[i]:.1f}" cy="{ys[i]:.1f}" r="4" fill="{ACCENT}" stroke="{BG}" stroke-width="2"/>'
                 + text(xs[i], ys[i] - 11, f"{peak} in a week", 12, INK, anchor, 600))
    return card(224, f"Contributions per week over the last year, peaking at {peak}", body, "contributions per week")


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


def languages_card(sizes):
    total = sum(sizes.values())
    top = sorted(sizes.items(), key=lambda kv: -kv[1])
    rows = top[:5]
    if len(top) > 5:
        rows.append(("Other", sum(n for _, n in top[5:])))
    body, left, right = "", 130, W - 90
    for i, (name, n) in enumerate(rows):
        y, share = 56 + i * 28, n / total
        pct = "<0.1%" if share < .001 else f"{share:.1%}"
        body += (text(left - 14, y + 10, name, 13, INK, "end")
                 + f'<rect x="{left}" y="{y}" width="{right - left}" height="12" rx="4" fill="{LEVELS[0]}"/>'
                 + f'<rect x="{left}" y="{y}" width="{max(4, (right - left) * share):.1f}" height="12" rx="4" fill="{ACCENT}"/>'
                 + text(W - 28, y + 10, pct, 13, MUTED, "end"))
    return card(66 + len(rows) * 28, "Languages by code size: " + ", ".join(n for n, _ in rows), body,
                "languages by code size")


def main():
    user = api(f"users/{USER}")
    repos = api(f"users/{USER}/repos?per_page=100&type=owner")
    sizes = {}
    for repo in repos:
        if not repo["fork"]:
            for name, n in api(f"repos/{repo['full_name']}/languages").items():
                sizes[name] = sizes.get(name, 0) + n

    year = calendar()
    today = max(year)
    days = {}
    for y in range(int(user["created_at"][:4]), today.year + 1):
        days.update(calendar(f"?from={y}-01-01&to={y}-12-31"))
    days.update(year)
    days = {d: v for d, v in days.items() if d <= today}
    current, longest = streaks(days, today)

    cards = {
        "stats.svg": stats_card([
            (f"{user['public_repos']:,}", "public repos"),
            (f"{sum(r['stargazers_count'] for r in repos):,}", "stars earned"),
            (f"{sum(n for n, _ in days.values()):,}", "total contributions"),
            (plural(current, "day"), "current streak"),
            (plural(longest, "day"), "longest streak"),
        ]),
        "activity.svg": activity_card(year),
        "heatmap.svg": heatmap_card(year),
    }
    if sizes:
        cards["languages.svg"] = languages_card(sizes)
    for name, svg in cards.items():
        (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
