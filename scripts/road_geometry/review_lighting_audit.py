#!/usr/bin/env python3
"""Extract early video frames and brightness evidence from real review jobs.

Run inside carla-worker: python review_lighting_audit.py OUTPUT JOB_ID [...].
Brightness crops are diagnostics, not guarantees of perception equivalence.
"""

import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image

from scenariominer.db import SessionLocal
from scenariominer.models import ReviewSimulation
from scenariominer.review_simulations import job_directory


def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    results = []
    with SessionLocal() as db:
        for job_id in sys.argv[2:]:
            job = db.get(ReviewSimulation, job_id)
            result = {"job_id": job_id, "status": job.status, "error": job.error}
            if job.status != "succeeded":
                results.append(result)
                continue
            directory = job_directory(job)
            manifest = json.loads((directory / "manifest.json").read_text())
            result["manifest"] = manifest
            result["physics_status"] = (job.physics_result or {}).get("status")
            result["views"] = {}
            for view, filename in manifest["artifacts"].items():
                samples = []
                for stamp in (0, 0.08, 0.2, 0.4, 1.0):
                    path = output / f"{job_id}-{view}-{stamp:.2f}.png"
                    subprocess.run([
                        imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y",
                        "-ss", str(stamp), "-i", str(directory / filename),
                        "-frames:v", "1", str(path),
                    ], check=True)
                    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=float)
                    # Fixed normalized crops: exclude ego/most markings from the
                    # near road. Sky applies only to chase/driver, not top view.
                    h, w = rgb.shape[:2]
                    crops = {"near_road": rgb[int(h * .8):int(h * .95), int(w * .1):int(w * .3)]}
                    if view != "top":
                        crops["sky"] = rgb[int(h * .05):int(h * .18), int(w * .3):int(w * .7)]
                    samples.append(dict(seconds=stamp, **{
                        name: {"mean_rgb": np.round(crop.mean(axis=(0, 1)), 3).tolist(),
                               "mean_luma": round(float((crop @ np.array([.2126, .7152, .0722])).mean()), 3)}
                        for name, crop in crops.items()
                    }))
                result["views"][view] = samples
            results.append(result)
    (output / "lighting_audit.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for result in results:
        print(result["job_id"], result["status"], result.get("views", {}).get("chase"))


if __name__ == "__main__":
    main()
