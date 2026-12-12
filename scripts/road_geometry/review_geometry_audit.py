"""Read-only lane/telemetry audit of review jobs; never loads a server world."""

import csv
import hashlib
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import carla


def audit(job):
    road = next((job / "inputs").glob("*.xodr"))
    raw = road.read_bytes()
    root = ET.fromstring(raw)
    model = carla.Map("source-audit", raw.decode("utf-8"))
    roles = defaultdict(list)
    with (job / "control_log.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["type_id"].startswith("vehicle."):
                roles[row["role"]].append(row)
    results = {}
    for role, rows in sorted(roles.items()):
        distance, excess, headings, junction = [], [], [], 0
        for row in rows:
            x, y = float(row["x"]), float(row["y"])
            wp = model.get_waypoint(carla.Location(x=x, y=y), project_to_road=True,
                                    lane_type=carla.LaneType.Driving)
            if wp is None:
                continue
            loc = wp.transform.location
            d = math.hypot(loc.x - x, loc.y - y)
            distance.append(d)
            excess.append(max(0, d - wp.lane_width / 2))
            junction += int(wp.is_junction)
            headings.append(abs((float(row["yaw_deg"]) - wp.transform.rotation.yaw + 180) % 360 - 180))
        results[role] = dict(total_samples=len(rows), projected_samples=len(distance),
                             center_distance_max_m=max(distance, default=None),
                             beyond_half_width_max_m=max(excess, default=None),
                             beyond_half_width_samples=sum(d > 0.25 for d in excess),
                             junction_samples=junction,
                             heading_difference_max_deg=max(headings, default=None))
    return dict(job_id=job.name, source_sha256=hashlib.sha256(raw).hexdigest(),
                road_count=len(root.findall("road")), junction_count=len(root.findall("junction")),
                connecting_road_count=sum(r.get("junction") != "-1" for r in root.findall("road")),
                markings=dict(Counter(m.get("type", "none") for m in root.findall(".//roadMark"))),
                vehicles=results, limitations=[
                    "Nearest-lane projection can switch branches in junctions.",
                    "Half-width distance is a diagnostic, not an exact polygon containment test.",
                    "No collision, sensor-equivalence or trajectory-reference pass is inferred."])


def main():
    output = Path(sys.argv[1])
    output.write_text(json.dumps([audit(Path(p)) for p in sys.argv[2:]], indent=2))
    print(output.read_text())


if __name__ == "__main__":
    main()
