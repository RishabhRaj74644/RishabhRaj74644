"""Draw the analytics cards in assets/ from public GitHub data.

Standard library only. If GitHub is unreachable or its markup changes, this exits
with an error before writing anything, so the README keeps the last good cards.
"""
import datetime as dt
import hashlib
import json
import math
import os
import re
import time
import urllib.request
from collections import deque
from html import escape
from pathlib import Path

USER = "RishabhRaj74644"
FIRST_YEAR = 2025  # When the account was created.
ASSETS = Path(__file__).resolve().parent.parent / "assets"
W = 846
BG, LINE, INK, MUTED, ACCENT = "#0a0f0d", "#1c2a22", "#e9f3ec", "#8fa398", "#39d353"
LEVELS = ["#151d19", "#0e4429", "#006d32", "#26a641", "#39d353"]
# Checked for colour-blind separation in this order; anything past four becomes "Other".
SERIES, OTHER = ["#1fa845", "#3987e5", "#c98500", "#d55181"], "#5b6b62"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,Ubuntu,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"


def get(url):
    headers = {"User-Agent": "profile-readme"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    for wait in (2, 5, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return r.read().decode("utf-8")
        except OSError as error:
            if wait is None:
                raise SystemExit(f"Could not fetch {url}: {error}")
            time.sleep(wait)


def api(path):
    return json.loads(get("https://api.github.com/" + path))


def calendar(query="", past=None):
    """Return {date: (count, level)} from a public contribution calendar.

    It covers every repo, plus private ones while the profile shows private
    contributions. Anything unreadable is an error, never a zero. `past` holds earlier
    days, needed to check the last year's total.
    """
    page = get(f"https://github.com/users/{USER}/contributions{query}")
    cells = {}
    for tag in re.findall(r"<td\b[^>]*data-date=[^>]*>", page):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        cells[a["id"]] = (dt.date.fromisoformat(a["data-date"]), int(a["data-level"]))
    days = {}
    for cell, text in re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', page):
        if cell in cells:
            n = re.match(r"\s*(No|[\d,]+) contributions?\b", text)
            if not n:
                raise SystemExit(f"Could not read calendar day {text!r}; cards left unchanged.")
            date, level = cells[cell]
            days[date] = (0 if n[1] == "No" else int(n[1].replace(",", "")), level)
    if len(days) < 300 or len(days) != len(cells) or (max(days) - min(days)).days + 1 != len(days):
        raise SystemExit(f"The contribution calendar has missing days ({len(days)} read); cards left unchanged.")
    total, shown = sum(n for n, _ in days.values()), re.search(r"([\d,]+)\s+contributions?\s+in\b", page)
    # The last year's headline can also count a few days just before the first one drawn.
    totals = [total]
    for back in range(1, 8 if past else 1):
        totals.append(totals[-1] + past.get(min(days) - dt.timedelta(back), (0,))[0])
    if not shown or int(shown[1].replace(",", "")) not in totals:
        raise SystemExit(f"The days add up to {total}, but GitHub shows {shown and shown[1]}; cards left unchanged.")
    return days


def history(today):
    """Return every calendar day from the start of the account."""
    days = {}
    for y in range(FIRST_YEAR, today.year + 1):
        days.update(calendar(f"?from={y}-01-01&to={y}-12-31"))
    return days


def streaks(days, today):
    """Return the (first, last) day of the current and longest streaks, or None.

    `today` is the UTC date. Commits count on their author's local date, so in India
    (UTC+5:30) tomorrow's square can already be filled; it then extends the streak.
    """
    runs, day = [], min(days)
    while day <= today + dt.timedelta(1):
        if days.get(day, (0,))[0]:
            if runs and runs[-1][1] == day - dt.timedelta(1):
                runs[-1] = (runs[-1][0], day)
            else:
                runs.append((day, day))
        day += dt.timedelta(1)
    # Today still counts as open: a streak only ends after a full empty day.
    current = runs[-1] if runs and runs[-1][1] >= today - dt.timedelta(1) else None
    return current, max(runs, key=lambda r: r[1] - r[0], default=None)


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
    """Return a round tick size and the axis top for values up to peak."""
    steps = (m * 10 ** e for e in range(7) for m in (1, 2, 5))
    tick = next(s for s in steps if s * 5 >= peak)
    return tick, tick * max(2, -(-peak // tick))


def streak_card(year, past, today):
    total = sum(n for n, _ in year.values())
    # Use the full history, so a streak is never cut off where the last year begins.
    current, longest = streaks({**past, **year}, today)
    body = "".join(f'<path d="M{x} 34V166" stroke="{LINE}"/>' for x in (282, 564))
    for x, value, label, note in ((141, f"{total:,}", "Total contributions", "in the last year"),
                                  (705, plural(length(longest), "day"), "Longest streak", span(longest))):
        body += (text(x, 88, value, 34, INK, "middle", 700) + text(x, 118, label, 14, ACCENT, "middle", 600)
                 + text(x, 142, note, 12, MUTED, "middle"))
    body += (f'<circle cx="423" cy="76" r="40" fill="none" stroke="{ACCENT}" stroke-width="5"/>'
             f'<circle cx="423" cy="36" r="14" fill="{BG}"/>'
             f'<path transform="translate(412 22)" fill="{ACCENT}" d="M12 0c1 5 8 8 8 15a8.5 8.5 0 0 1-17 0c0-3 1.5-5 3-7 .5 2 1.5 3 2.500 3C8 7 9 3 12 0z"/>'
             + text(423, 87, length(current), 32, INK, "middle", 700)
             + text(423, 142, "Current streak", 14, ACCENT, "middle", 600)
             + text(423, 164, span(current), 12, MUTED, "middle"))
    return card(196, f"{total:,} contributions in the last year, current streak {plural(length(current), 'day')}, "
                     f"longest streak {plural(length(longest), 'day')}", body)


def overview_card(year):
    months = {}
    for day, (n, _) in year.items():
        months[day.replace(day=1)] = months.get(day.replace(day=1), 0) + n
    months = sorted(months.items())
    left, right, top, base = 52, W - 28, 62, 178
    tick, ceiling = scale(max(n for _, n in months))
    points = [(left + (right - left) * i / (len(months) - 1), base - (base - top) * n / ceiling)
              for i, (_, n) in enumerate(months)]
    body = ""
    for v in range(0, ceiling + 1, tick):
        y = base - (base - top) * v / ceiling
        body += f'<path d="M{left} {y:.1f}H{right}" stroke="{LINE}"/>' + text(left - 12, y + 4, v, anchor="end")
    body += area(points, base)
    for (x, _), (month, _) in zip(points, months):
        body += text(x, base + 22, f"{month:%b}", anchor="middle")
    return card(216, "Contributions per month over the last year", body, "contributions per month")


def snake_route(cells, food, length):
    """Plan a closed walk over the grid that visits every food cell.

    Always heads for the nearest food left, and never runs into its own body.
    """
    def path_to(goals):
        body = {cell: i for i, cell in enumerate(reversed(route[-length:]))}
        queue, came = deque([(route[-1], 0)]), {route[-1]: None}
        while queue:
            cell, steps = queue.popleft()
            if cell in goals and steps:
                path = []
                while came[cell] is not None:
                    path.append(cell)
                    cell = came[cell]
                return path[::-1]
            col, row = cell
            for nxt in ((col + 1, row), (col, row + 1), (col, row - 1), (col - 1, row)):
                # A body cell is free again once the tail has moved off it.
                if nxt in cells and nxt not in came and steps + 1 >= length - body.get(nxt, length):
                    came[nxt] = cell
                    queue.append((nxt, steps + 1))
        raise SystemExit("The snake got stuck; cards left unchanged.")

    route = [(0, row) for row in range(6, -1, -1)]
    left = set(food) - set(route)
    while left:
        route += path_to(left)
        left -= set(route)
    # Come back in from the right, so the loop restarts without a U-turn.
    if route[-1] != (1, 6):
        route += path_to({(1, 6)})
    return route


def heatmap_card(year):
    first = min(year)
    first -= dt.timedelta((first.weekday() + 1) % 7)
    left, top, pitch, month = 58, 44, 14.3, None
    labels, tiles, css, days = "", "", "", {}
    for day in sorted(year):
        days[divmod((day - first).days, 7)] = day
    # Let the snake use the blank rest of the current week, or it could enter it and not get out.
    grid = {(col, row) for col in range(max(days)[0] + 1) for row in range(7)}
    route = snake_route(grid, [c for c, d in days.items() if year[d][1]], 5)
    seconds = len(route) * .13
    eaten = {}
    for i, cell in enumerate(route):
        eaten.setdefault(cell, 100 * i / len(route))
    regrow = min(99, max(95, max((eaten[c] for c, d in days.items() if year[d][1]), default=0) + 1))
    for (col, row), day in days.items():
        n, level = year[day]
        x, y = left + col * pitch, top + row * pitch
        if row == 0:
            if day.month != month and month is not None and col < 52:
                labels += text(x, top - 12, f"{day:%b}")
            month = day.month
        name = ""
        if level:
            at = eaten[col, row]
            name = f' class="t" style="animation-name:t{col}-{row}"'
            css += (f"@keyframes t{col}-{row}{{0%,{at:.2f}%{{fill:{LEVELS[level]}}}"
                    f"{at + .4:.2f}%,{regrow:.2f}%{{fill:{LEVELS[0]}}}}}")
        tiles += (f'<rect{name} x="{x:.1f}" y="{y:.1f}" width="12" height="12" rx="3" fill="{LEVELS[level]}">'
                  f"<title>{plural(n, 'contribution')} on {day}</title></rect>")
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        labels += text(left - 10, top + row * pitch + 10, name, anchor="end")
    y = top + 7 * pitch + 12
    labels += text(W - 28 - 116, y + 10, "Less", anchor="end") + text(W - 28, y + 10, "More", anchor="end")
    for i, color in enumerate(LEVELS):
        labels += f'<rect x="{W - 136 + i * 14.3:.1f}" y="{y:.1f}" width="12" height="12" rx="3" fill="{color}"/>'

    # Only corners need a keyframe: between them the snake moves in a straight line.
    moves = ""
    for i, (col, row) in enumerate(route + route[:1]):
        before, after = route[i - 1], route[(i + 1) % len(route)]
        if i in (0, len(route)) or (before[0] != after[0] and before[1] != after[1]):
            moves += (f"{100 * i / len(route):.3f}%{{transform:translate({left + 6 + col * pitch:.1f}px,"
                      f"{top + 6 + row * pitch:.1f}px)}}")
    snake = ""
    for i in range(9, -1, -1):  # Tail first, so the head is drawn on top.
        delay = i * .065 - seconds
        snake += (f'<circle class="s" r="{7 - i * .4:.1f}" fill="{"#eafff0" if i == 0 else "#a6f7b8"}" '
                  f'style="animation-delay:{delay:.3f}s"/>')
    style = (f"<style>.s{{display:none}}@media (prefers-reduced-motion:no-preference){{"
             f".s{{display:inline;animation:s {seconds:.2f}s linear infinite}}"
             f".t{{animation-duration:{seconds:.2f}s;animation-timing-function:linear;animation-iteration-count:infinite}}}}"
             f"@keyframes s{{{moves}}}{css}</style>")
    return card(182, "Contribution calendar for the last year, with a snake eating the green tiles",
                style + labels + tiles + snake)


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


def version_images(cards):
    """Give each card's README link a version, so browsers never show an old copy."""
    readme = ASSETS.parent / "README.md"
    page = readme.read_text(encoding="utf-8")
    for name, svg in cards.items():
        version = hashlib.sha256(svg.encode("utf-8")).hexdigest()[:10]
        page = re.sub(rf"(\./assets/{re.escape(name)})(\?v=\w+)?", rf"\g<1>?v={version}", page)
    readme.write_text(page, encoding="utf-8", newline="\n")


def main():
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

    if not by_size:
        raise SystemExit("GitHub returned no repository languages; cards left unchanged.")

    today = dt.datetime.now(dt.timezone.utc).date()
    past = history(today)
    year = calendar(past=past)
    if max(year) < today - dt.timedelta(1):
        raise SystemExit(f"The contribution calendar is out of date (ends {max(year)}); cards left unchanged.")
    cards = {
        "streak.svg": streak_card(year, past, today),
        "overview.svg": overview_card(year),
        "heatmap.svg": heatmap_card(year),
        "languages.svg": languages_card(by_repo, by_size),
    }
    for name, svg in cards.items():
        (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")
    version_images(cards)


if __name__ == "__main__":
    main()
