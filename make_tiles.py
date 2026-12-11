"""Build the offline basemap: tiles/basemap.pmtiles (run once while online; needs Java 21+).

    python make_tiles.py                          # whole world, zoom 0-14 (~720 MB)
    python make_tiles.py --maxzoom 10             # ~95 MB (zoom 12: ~270 MB)
    python make_tiles.py --bounds 8,54.5,13.5,60  # one area only (min lon, min lat, max lon, max lat)

The map is sea only: coastlines (OpenStreetMap water polygons, generalised Natural Earth
oceans at low zoom) and the names of oceans, seas, bays, straits etc. (Natural Earth).
Nothing on land. What goes in is defined in sea_tiles.yml.

The map stays usable when zoomed in past --maxzoom (MapLibre enlarges the last tiles), but
the coastline gets coarser. Each extra zoom level makes the file ~1.7x bigger.

Downloads (~1 GB, reused on later runs) go in tiles/data/sources/. Delete it afterwards
if you need the space; only tiles/basemap.pmtiles is used by the app.
"""
import argparse
import subprocess
import urllib.request
from pathlib import Path

JAR_URL = "https://github.com/onthegomap/planetiler/releases/latest/download/planetiler.jar"
BASE = Path(__file__).parent
TILES = BASE / "tiles"
SCHEMA = BASE / "sea_tiles.yml"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--maxzoom", type=int, default=14)  # 723 MB for the world; 15 would pass 1 GB
ap.add_argument("--bounds", help="min lon,min lat,max lon,max lat (default: whole world)")
args = ap.parse_args()

TILES.mkdir(exist_ok=True)
jar = TILES / "planetiler.jar"
if not jar.exists():
    print("fetching", JAR_URL)
    urllib.request.urlretrieve(JAR_URL, jar)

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
