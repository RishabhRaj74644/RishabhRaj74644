"""Serve one analytics card, drawn from the contribution calendar as it is right now.

Runs as a Vercel function: /api/card?name=streak, overview or heatmap.
"""
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_stats as stats

CARDS = {"streak": stats.streak_card, "overview": stats.overview_card, "heatmap": stats.heatmap_card}
SAVED = f"https://raw.githubusercontent.com/{stats.USER}/{stats.USER}/main/assets/"


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = parse_qs(urlparse(self.path).query).get("name", ["streak"])[0]
        if name not in CARDS:
            self.send_error(404)
            return
        try:
            svg = CARDS[name](stats.calendar()).encode("utf-8")
        except (Exception, SystemExit) as error:
            # GitHub is unreachable or changed its markup: show the last saved card.
            print(f"{name}: {error!r}", file=sys.stderr)
            self.send_response(302)
            self.send_header("Location", f"{SAVED}{name}.svg")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
        # Browsers and GitHub's image proxy must re-check; Vercel reuses a card for a minute.
        self.send_header("Cache-Control", "no-cache, max-age=0, must-revalidate")
        self.send_header("Vercel-CDN-Cache-Control", "max-age=60")
        self.end_headers()
        self.wfile.write(svg)
