# onboard-map: Vessel and platform live locations

Flask + SQLite backend, MapLibre GL JS frontend, time slider with playback.
Reads position fixes from CSV/GeoJSON files in `data/`, rescans every 10 s, page refreshes every 30 s.


See a live demo at http://callumrollo.com:5000/

Requirements:

- Python 3.9+
- Java 21+

## Run

```bash
pip install flask
python get_vendor.py        # once, while online: MapLibre, PMTiles reader, fonts -> static/vendor/
python make_tiles.py        # once, while online (needs Java 21+): basemap -> tiles/basemap.pmtiles
python fake_data.py         # terminal 1: 6 h of fake history, then a fix per minute
python app.py               # terminal 2: http://localhost:5000
```

Go to  http://localhost:5000 to see the map

## Basemap

`make_tiles.py` builds a world map with [Planetiler](https://github.com/onthegomap/planetiler):
detailed OpenStreetMap coastlines, plus the names of oceans, seas, bays and straits and
country borders and names from Natural Earth. There is no other land detail. What goes in
is defined in `sea_tiles.yml`, using OpenMapTiles layer names. The borders are generalised
(~1 km), so they don't follow the coastline exactly when zoomed right in.

```bash
python make_tiles.py                           # whole world, zoom 0-14 (~750 MB, ~7 min)
python make_tiles.py --maxzoom 10              # ~95 MB (zoom 12: ~270 MB)
python make_tiles.py --bounds 8,54.5,13.5,60   # one area only: min lon,lat,max lon,lat
```

The result is one file, `tiles/basemap.pmtiles`, which the app serves itself, so no
tileserver is needed. Zooming in past `--maxzoom` still works, with a coarser coastline. The
build downloads ~1 GB into `tiles/data/sources/` (reused on later runs, safe to delete).


**N.B. do the above BEFORE GOING TO SEA to download the necessary libraries and tiles**


## Input formats

Put data from whatever platforms you want to show in the `data` folder in one of the followinf formats:

CSV, one fix per row (column names are case-insensitive; aliases in `ingest.py`):

```
platform,time,lat,lon
RV Skagerak,2026-12-10T14:16:00Z,57.5,11.161
```

GeoJSON: a FeatureCollection of Points with `platform` and `time` properties.
If there's no platform column/property, the file name is used.
Time can be ISO 8601 (no zone = UTC), epoch seconds or epoch ms.

Files may be appended to or rewritten at any time: duplicates are ignored, and a
half-written line or file is skipped and picked up on the next scan. Write GeoJSON
via temp file + rename (as `fake_data.py` does) so it's never read half-finished.

## Files

| file | what |
|---|---|
| `app.py` | Flask server: `/api/config`, `/api/fixes?after=<cursor>` (incremental), basemap file and fonts |
| `ingest.py` | file parsing, SQLite schema, background scanner |
| `static/app.js` | map, tracks, markers, slider, playback, live mode |
| `static/basemap-style.json` | basemap colours and layers |
| `make_tiles.py`, `sea_tiles.yml` | build `tiles/basemap.pmtiles` |
| `fake_data.py` | ship survey (CSV), 2 drifters (CSV), glider surfacing every 15 min (GeoJSON) |

Delete `tracks.sqlite` to start with an empty history.

---------------------


## Additional options

The map's look is in `static/basemap-style.json` (editable with
[Maputnik](https://maplibre.org/maputnik/)); labels can only use the fonts in `get_vendor.py`.
That file is the default light theme. The dark theme (button at bottom right, remembered per
browser) swaps in the colours in `DARK_PAINT` in `static/app.js`; panel and platform colours
for both themes are CSS variables at the top of `static/index.html`.

### Tiles from your own tileserver

Useful if the vessel has a tileserver or you've tiled up ice imagery etc.

```bash
TILE_URL="http://localhost:8080/styles/basic-preview/{z}/{x}/{y}.png" python app.py   # raster XYZ
STYLE_URL="http://localhost:8080/styles/basic-preview/style.json" python app.py       # vector style
```

Either one replaces the PMTiles basemap. With no basemap at all you get a plain lat/lon grid.

Raster tiles are proxied through the app (`/tiles/z/x/y`), so the tileserver needs no
CORS headers. Tiles it doesn't have are replaced by a transparent tile, and the first
few missing URLs are logged in the app's terminal. If every tile is missing:

- `TILE_SCHEME=tms`: the tileset numbers rows from the bottom (common for MBTiles exports)
- `TILE_MAXZOOM=<n>`: the highest zoom the tileset has; MapLibre enlarges tiles beyond it
