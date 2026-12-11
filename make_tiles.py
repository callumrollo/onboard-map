"""Build the offline basemap: tiles/basemap.pmtiles (run once while online; needs Java 21+).

    python make_tiles.py                          # whole world, zoom 0-14 (~750 MB)
    python make_tiles.py --maxzoom 10             # ~95 MB (zoom 12: ~270 MB)
    python make_tiles.py --bounds 8,54.5,13.5,60  # one area only (min lon, min lat, max lon, max lat)

The map shows the sea and countries only: coastlines (OpenStreetMap water polygons,
generalised Natural Earth oceans at low zoom), names of oceans, seas, bays, straits etc.,
and country borders and names (Natural Earth). No other land detail. What goes in is
defined in sea_tiles.yml.

The map stays usable when zoomed in past --maxzoom (MapLibre enlarges the last tiles), but
the coastline gets coarser. Each extra zoom level makes the file ~1.7x bigger.

Downloads (~1 GB, reused on later runs) go in tiles/data/sources/. Delete it afterwards
if you need the space; only tiles/basemap.pmtiles is used by the app.
"""
import argparse
import json
import struct
import subprocess
import urllib.request
import zipfile
from pathlib import Path

JAR_URL = "https://github.com/onthegomap/planetiler/releases/latest/download/planetiler.jar"
BASE = Path(__file__).parent
TILES = BASE / "tiles"
SCHEMA = BASE / "sea_tiles.yml"
COUNTRIES_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"
LABELS = TILES / "data" / "country_labels.geojson"   # read by sea_tiles.yml


def dbf_records(data):
    """Rows of a dBase (.dbf) table as dicts of strings: a shapefile's attribute table."""
    count, header_len, record_len = struct.unpack("<IHH", data[4:12])
    fields, off = [], 32
    while data[off] != 0x0D:
        fields.append((data[off:off + 11].split(b"\0")[0].decode(), data[off + 16]))
        off += 32
    for i in range(count):
        rec, pos = data[header_len + i * record_len: header_len + (i + 1) * record_len], 1
        if rec[:1] == b"*":       # deleted row
            continue
        row = {}
        for name, length in fields:
            row[name] = rec[pos:pos + length].decode("utf-8", "replace").strip("\0 ")
            pos += length
        yield row


def write_country_labels():
    """One point per country at Natural Earth's hand-placed label position (LABEL_X/Y).
    A point computed from the country's outline can land on an outlying island,
    e.g. Norway's on Svalbard."""
    src = TILES / "data" / "sources" / "ne_10m_admin_0_countries.zip"
    if not src.exists():
        print("fetching", COUNTRIES_URL)
        src.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(COUNTRIES_URL, src)
    with zipfile.ZipFile(src) as z:
        dbf = z.read(next(n for n in z.namelist() if n.endswith(".dbf")))
    features = [{
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [float(row["LABEL_X"]), float(row["LABEL_Y"])]},
        "properties": {"name": row["NAME"], "iso_a2": row["ISO_A2_EH"],
                       "min_label": float(row["MIN_LABEL"]), "max_label": float(row["MAX_LABEL"])},
    } for row in dbf_records(dbf) if row["LABEL_X"] and row["LABEL_Y"]]
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    LABELS.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    print(f"wrote {len(features)} country labels -> {LABELS}")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--maxzoom", type=int, default=14)  # 753 MB for the world; 15 would pass 1 GB
ap.add_argument("--bounds", help="min lon,min lat,max lon,max lat (default: whole world)")
args = ap.parse_args()

TILES.mkdir(exist_ok=True)
jar = TILES / "planetiler.jar"
if not jar.exists():
    print("fetching", JAR_URL)
    urllib.request.urlretrieve(JAR_URL, jar)

write_country_labels()

# Run inside tiles/: planetiler writes its downloads relative to the working directory,
# and its default (./data) would land in the app's input folder.
cmd = [
    "java", "-Xmx4g", "-jar", jar.name, "generate-custom", f"--schema={SCHEMA.resolve()}",
    "--download", "--tmpdir=tmp",
    "--minzoom=0", f"--maxzoom={args.maxzoom}",
    "--output=basemap.pmtiles", "--force",
]
if args.bounds:
    cmd.append(f"--bounds={args.bounds}")
subprocess.run(cmd, cwd=TILES, check=True)
print("done ->", TILES / "basemap.pmtiles")
