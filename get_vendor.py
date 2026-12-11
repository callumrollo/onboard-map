"""Download MapLibre GL JS, the PMTiles reader and label fonts into static/vendor/.

Run once while online; the app then runs offline.
"""
import urllib.parse
import urllib.request
from pathlib import Path

MAPLIBRE = "5"   # pin exact versions (e.g. "5.6.0") for reproducible deployments
PMTILES = "4"
# Glyphs for map labels, as used by static/basemap-style.json. Only the Latin ranges are
# fetched (covers Scandinavian names); the app answers other ranges with an empty glyph set.
FONT_URL = "https://protomaps.github.io/basemaps-assets/fonts/{font}/{range}.pbf"
FONTS = ["Noto Sans Regular", "Noto Sans Italic"]
RANGES = ["0-255", "256-511", "8192-8447"]

DEST = Path(__file__).parent / "static" / "vendor"


def fetch(url, path):
    print("fetching", url)
    path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, path)


for name in ("maplibre-gl.js", "maplibre-gl.css"):
    fetch(f"https://unpkg.com/maplibre-gl@{MAPLIBRE}/dist/{name}", DEST / name)
fetch(f"https://unpkg.com/pmtiles@{PMTILES}/dist/pmtiles.js", DEST / "pmtiles.js")
for font in FONTS:
    for r in RANGES:
        fetch(FONT_URL.format(font=urllib.parse.quote(font), range=r), DEST / "fonts" / font / f"{r}.pbf")
print("done ->", DEST)
