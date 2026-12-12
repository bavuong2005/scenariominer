# ScenarioMiner applications

The ScenarioMiner product implementation lives in `apps/api` and `apps/web`. The educational FastAPI/LangGraph starter under `src/` remains unchanged.

## Run with Docker Compose

From the repository root:

```bash
docker compose up --build
```

- Web UI: http://localhost:3000
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

Compose starts Next.js, FastAPI, a Celery worker, Redis and PostgreSQL. Named volumes persist PostgreSQL, Redis queue data and scenario artifacts. By default (`MOCK_PIPELINE=true`) the worker uses the deterministic `MockPipeline`; its data and simulator result are explicitly marked mock and do not represent real detection or esmini execution.

The shared API/worker image uses Python 3.12 so the backend and in-process pipeline run on the same interpreter.

### Real pipeline (AV2 + esmini)

```bash
# Host folder of the AV2 val split (one sub-folder per scenario), mounted read-only.
MOCK_PIPELINE=false AV2_VAL_HOST_DIR="/path/to/av2/val" docker compose up --build
```

Put `MOCK_PIPELINE=false` and `AV2_VAL_HOST_DIR` in `.env` so a plain `docker compose up` keeps using the real pipeline. Without `AV2_VAL_HOST_DIR` the val split is the single sample scene in `apps/api/tests/fixtures/av2/val`. Only the val split is mounted; a Run on `av2_train` fails with a clear "data folder not found" message (mount a train folder at `/var/lib/scenariominer/datasets/av2/train` via `docker-compose.override.yml` if needed).

The API image downloads esmini v3.11.0 (Linux, sha256-pinned) to `/opt/esmini/bin`. `RealPipeline` (`apps/api/scenariominer/pipeline_core/`) runs normalize → detect (`cut_in`, `hard_braking`, `pedestrian_crossing`) → parameters → `.xosc`/`.xodr` + one esmini run per event, and the worker stores the files under `scenarios/<id>/`. Only `av2_val`/`av2_train` are accepted; `custom` returns `DATASET_ACCESS_DENIED` until dataset registration exists. `max_scenes` defaults to 500 but has no hard cap. Measured on `av2_val` in the container with the Celery worker at `--concurrency=1`: 50 scenes in 16 s, 500 scenes in 158 s, about 0.32 s per scene including esmini. Existing PostgreSQL volumes get the new nullable columns automatically at startup (`ensure_schema`).

Tests: `pytest apps/api/tests` (set `ESMINI_BIN` to also run the esmini test).

The UI offers demo engineer/reviewer identities. The API accepts `Bearer demo-engineer` or `Bearer demo-reviewer`. This demo authentication is for local development only and must be replaced before deployment. The internal dataset adapter is not enabled by the mock pipeline; the mock does not read the submitted path. Configure data roots and implement dataset registration/authorization before connecting a real pipeline.

## Pipeline integration seam

### Review a new scenario with 2D, esmini or CARLA

Run the real AV2 pipeline and submit a scenario as Engineer. Switch to Reviewer, open **Hàng duyệt**, and select a simulator and camera. **2D** plays the stored trajectory. **esmini** launches the reviewer's desktop copy with the scenario ZIP and the chosen chase/driver/top preset; native esmini controls remain available in its window. **CARLA** projects the initial positions and pedestrian path onto Town05, then records chase, driver and top videos during the same job and timeline. The CARLA screening plays all available angles with shared playback and seeking. Older CARLA jobs with one video remain available as chase. The Town05 videos visualize the scenario on a different road.

For the esmini desktop window, start the launcher from the repository root in a PowerShell window and keep it running while reviewing at `http://localhost:3000`. This uses Windows PowerShell and does not require a separate Python install:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\esmini_launcher.ps1 -EsminiPath 'C:\path\to\esmini\bin\esmini.exe'
```

Use the path to your own esmini installation. The launcher listens only on `127.0.0.1:8765`.

The scenario ZIP includes `esmini/` and `carla/`, each with its own `.xosc` and the matching `straight_road.xodr`. To run the CARLA copy, start CARLA 0.9.16 and pass `carla/<code>.xosc` to ScenarioRunner 0.9.16 with `--openscenario`. This copy uses the included road.

To run both the CARLA worker and server in Docker, use the extra Compose file:

```powershell
docker compose -f docker-compose.yml -f docker-compose.carla.yml --profile carla up --build -d
docker compose -f docker-compose.yml -f docker-compose.carla.yml --profile carla logs -f carla-server carla-worker
```

This pulls `carlasim/carla:0.9.16` on first use. It requires an NVIDIA GPU available to the Linux container with working graphics/Vulkan support. Linux with NVIDIA Container Toolkit is the deployment target. Docker Desktop on Windows uses WSL 2 for GPU passthrough, but verify that CARLA can render on that setup before relying on it. The server starts with Low graphics and renders offscreen to produce review videos. Wait for the simulator to initialize before starting a job. The CARLA server ports stay inside the Compose network. See [CARLA in Docker](https://carla.readthedocs.io/en/0.9.16/build_docker/) and [Docker Desktop GPU support](https://docs.docker.com/desktop/features/gpu/).

To use a separate CARLA 0.9.16 server, start it with rendering enabled and run the base Compose file:

```powershell
$env:MOCK_PIPELINE = 'false'
$env:CARLA_REVIEW_ENABLED = 'true'
docker compose --profile carla up --build -d
```

The worker image contains ScenarioRunner 0.9.16 and the Python client. It connects to `host.docker.internal:2000` by default. Set `CARLA_HOST` and `CARLA_PORT` to use another reachable server. The CARLA RPC and streaming ports must be reachable from the worker. Use a server reserved for review runs because a job can load a new OpenDRIVE world. The worker handles one CARLA job at a time. On a fresh clone the default val fixture is sufficient to produce real draft scenarios.

`apps/api/scenariominer/pipeline.py` holds `MockPipeline` and `RealPipeline` behind the `run(...) -> PipelineResult` interface (contract in `docs/data_model.md`). The Celery task owns asynchronous execution, persistence and Run progress. Keep the API routes and UI payload stable when integrating the real detector/generator. The `.xosc` emitted by the mock is a development placeholder and is not claimed to be executable by esmini; only real runs produce esmini-validated files.
