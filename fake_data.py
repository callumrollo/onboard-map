"""Generate fake platform positions in the Kattegat, in the formats the app reads.

    python fake_data.py                    # 6 h backfill, then a new fix every 60 s
    python fake_data.py --interval 10      # faster, for testing

Writes into ./data:
    ship_nav.csv    RV "Skagerak" running a lawnmower survey     (CSV, appended)
    drifters.csv    two surface drifters in one file             (CSV, appended)
    glider.geojson  a glider that only reports when surfacing    (GeoJSON, rewritten atomically)
"""
import argparse
import csv
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ORIGIN = (57.55, 11.25)          # lat, lon: open water west of Gothenburg
NM_LAT = 1 / 60                  # degrees latitude per nautical mile
NM_LON = 1 / (60 * math.cos(math.radians(ORIGIN[0])))


def offset(east_nm, north_nm):
    return ORIGIN[0] + north_nm * NM_LAT, ORIGIN[1] + east_nm * NM_LON


def ship(dt):
    """8 kn lawnmower: 6 nm east-west legs, 1 nm apart, 6 legs, then start over."""
    leg, step, legs, speed = 6.0, 1.0, 6, 8.0
    period = legs * (leg + step)
    s = (dt / 3600 * speed) % period
    i, r = divmod(s, leg + step)
    going_east = int(i) % 2 == 0
    if r < leg:
        east = r if going_east else leg - r
        north = i * step
    else:
        east = leg if going_east else 0.0
        north = i * step + (r - leg)
    return offset(east - 3, north - 3)


def drifter(dt, k):
    """Mean drift plus a semidiurnal tidal loop."""
    h = dt / 3600
    w = 2 * math.pi / 12.42
    east = -4 + 0.35 * h * (1 if k == 0 else 0.8) + 0.6 * math.sin(w * h + k)
    north = 2 + 0.15 * h * (1 if k == 0 else -0.5) + 0.4 * math.cos(w * h + k)
    return offset(east, north + 2 * k)


def glider(dt):
    h = dt / 3600
    return offset(4 + 0.4 * h + 0.3 * math.sin(h / 2), -5 + 0.25 * h)


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def append_csv(path, rows):
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["platform", "time", "lat", "lon"])
        w.writerows(rows)


def write_geojson_atomic(path, fixes):
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature",
         "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
         "properties": {"platform": "Glider SG-01", "time": iso(t)}}
        for t, lat, lon in fixes]}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(fc))
    os.replace(tmp, path)       # readers never see a half-written file


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=Path(__file__).parent / "data", type=Path)
    ap.add_argument("--interval", type=float, default=60, help="seconds between fixes")
    ap.add_argument("--backfill-hours", type=float, default=6)
    ap.add_argument("--glider-every", type=float, default=15 * 60, help="glider surfacing interval, s")
    args = ap.parse_args()
    args.data_dir.mkdir(parents=True, exist_ok=True)

    now = time.time()
    # Fixed epoch (12 h before today's UTC midnight) and a fixed time grid, so a
    # restart regenerates the same (platform, time) fixes and the DB dedupes them.
    t0 = (now // 86400) * 86400 - 12 * 3600
    glider_fixes = []

    def emit(t):
        dt = t - t0
        lat, lon = ship(dt)
        append_csv(args.data_dir / "ship_nav.csv", [["RV Skagerak", iso(t), f"{lat:.6f}", f"{lon:.6f}"]])
        rows = []
        for k, name in enumerate(["Drifter D-17", "Drifter D-18"]):
            lat, lon = drifter(dt, k)
            rows.append([name, iso(t), f"{lat:.6f}", f"{lon:.6f}"])
        append_csv(args.data_dir / "drifters.csv", rows)
        if dt % args.glider_every < args.interval:      # glider at the surface
            glider_fixes.append((t, *glider(dt)))
            write_geojson_atomic(args.data_dir / "glider.geojson", glider_fixes)

    start = now - args.backfill_hours * 3600
    t = t0 + math.ceil((start - t0) / args.interval) * args.interval
    while t <= now:
        emit(t)
        t += args.interval
    print(f"backfilled {args.backfill_hours} h into {args.data_dir}; now writing every {args.interval:g} s (Ctrl+C to stop)")
    while True:
        time.sleep(max(0, t - time.time()))
        emit(t)
        t += args.interval


if __name__ == "__main__":
    main()
