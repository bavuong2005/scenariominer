# ScenarioMiner

**Real-to-Sim ADAS Scenario Mining & Multi-Simulator Verification Platform**

ScenarioMiner extracts safety-critical driving events from public **Argoverse 2 Motion Forecasting** logs, reconstructs real curved road networks into **ASAM OpenDRIVE (`.xodr`)**, synthesizes parameterized **ASAM OpenSCENARIO (`.xosc`)** test cases, validates them across **esmini** and **CARLA 0.9.16 (OpenDRIVE)**, and gates them through a web-based engineering & reviewer approval workflow.

---

## Demo Walkthrough

[![ScenarioMiner Demo Video][(https://img.youtube.com/vi/yuP5mzNNAA8/maxresdefault.jpg)](https://www.youtube.com/watch?v=yuP5mzNNAA8)](https://www.youtube.com/watch?v=_VAdMDVFvl4)

> **Watch on YouTube:** [Full Platform Demo (Vietnamese narration — UI, 2D replay & 3-angle CARLA OpenDRIVE review)](https://www.youtube.com/watch?v=yuP5mzNNAA8)

---

## Key Capabilities

- **5 Critical ADAS Event Classes:** `cut_in`, `hard_braking`, `pedestrian_crossing`, `cut_out`, and `oncoming_intrusion`.
- **Hybrid ML Event Detection (`rule_ml`):** Combines loose kinematic candidate rules with a **177-feature XGBoost** ensemble (`models/event_filter/`) trained on 4,203 human-reviewed cases across 20,000 Argoverse 2 logs.
- **True Road Geometry Reconstruction (`av2_c2`):** Converts Argoverse 2 lane graphs directly into curved/intersection OpenDRIVE maps rather than flattening scenes onto straight road templates.
- **Multi-Simulator Verification (`esmini` + `CARLA OpenDRIVE`):** Runs kinematic physics checks (`R14a`), 3-camera synchronized CARLA OpenDRIVE rendering (`chase`, `driver`, `top`) with collision-free procedural urban scenery (`opendrive-scenery-v7`), and sim-to-sim speed-tracking verification (`V3`, policy `1.2.0`).
- **Role-Based Review Workflow:** Async FastAPI + Celery/Redis + PostgreSQL backend with a Next.js workspace for log ingestion, parameter variant generation, multi-view video inspection, and scenario library approval.

---

## System Architecture

```mermaid
flowchart LR
    A["Argoverse 2 Logs<br/>(Parquet + Map JSON)"] --> B["Trajectory Normalization"]
    B --> C["Hybrid Detector<br/>(Loose Rules + 177-Feature XGBoost)"]
    C --> D["AV2-to-OpenDRIVE (c2)<br/>& Parameterized OpenSCENARIO (.xosc)"]
    D --> E["esmini Simulation<br/>& Physics Checks (R14a)"]
    E --> F["CARLA 0.9.16 OpenDRIVE<br/>3-Camera Capture & Tracking (V3)"]
    F --> G["Next.js Review Queue<br/>(Engineer / Reviewer)"]
    G --> H["Approved Scenario Library<br/>& ZIP Export"]
```

---

## Benchmark Highlights

Full methodology, Wilson 95% confidence intervals, per-class breakdowns, and industry comparisons (WOSAC, nuPlan, CARLA Leaderboard, ISO 34502) are documented in [`report/benchmark_fidelity.md`](report/benchmark_fidelity.md) and [`docs/BENCHMARK_DETECTOR.md`](docs/BENCHMARK_DETECTOR.md).

### 1. Event Detection: Rule-Based (`4.4.0`) vs. Loose Rules + ML (`XGBoost`)

Evaluated on **790 held-out test cases** (log-level 80/20 split from 4,203 human-reviewed candidates mined across 20,000 Argoverse 2 `val` logs):

| Event Class | Method | Precision | Recall | **F1** |
|---|---|---:|---:|---:|
| `cut_in` | Rule `4.4.0` | `0.735` | `0.587` | `0.652` |
| | **Loose Rules + ML** | **`0.757`** | **`0.779`** | **`0.768`** |
| `hard_braking` | Rule `4.4.0` | **`0.931`** | `0.458` | `0.614` |
| | **Loose Rules + ML** | `0.839` | **`0.797`** | **`0.817`** |
| `pedestrian_crossing` | Rule `4.4.0` | **`0.952`** | `0.561` | `0.706` |
| | **Loose Rules + ML** | `0.942` | **`1.000`** | **`0.970`** |
| `cut_out` *(small test n=15)* | Rule `4.4.0` | `0.333` | `0.133` | `0.190` |
| | **Loose Rules + ML** | **`0.524`** | **`0.733`** | **`0.611`** |
| `oncoming_intrusion` *(small test n=8)* | Rule `4.4.0` | `0.333` | `0.125` | `0.182` |
| | **Loose Rules + ML** | **`0.500`** | **`0.375`** | **`0.429`** |
| **All 5 Classes (Micro)** | Rule `4.4.0` | **`0.854`** | `0.528` | `0.652` |
| | **Loose Rules + ML** | `0.853` | **`0.889`** | **`0.871`** |
| **All 5 Classes (Macro Avg)** | Rule `4.4.0` | `0.657` | `0.373` | `0.469` |
| | **Loose Rules + ML** | **`0.712`** | **`0.737`** | **`0.719`** |

### 2. Real-to-Sim & Cross-Simulator Fidelity (`Log ↔ esmini ↔ CARLA OpenDRIVE`)

Evaluated on **79 Argoverse 2 scenes** using the default `rule_ml` (`4.4.0+ml`) detector, `av2_c2` road reconstruction, and official physics policy `1.2.0`:

| Validation Tier | Scope | Key Metrics |
|---|---|---|
| **Tier B: `Log ↔ esmini`** | 79 scenes → **78 scenarios** in **151.6 s** (`0` scene errors) | Median ADE: **`0.30 m`** (P90 `0.88 m`) · Lateral RMSE: **`0.22 m`** · Min-distance error: **`0.11 m`** · Conflict match: **`79.5%`** exact / **`92.3%`** within 1 level · R14a physics pass: **`83.3%`** (`65/78`) |
| **Tier C: `esmini ↔ CARLA OpenDRIVE`** | **30 / 30** reliable 3-camera renders (`10` cut-in, `10` ped, `5` braking, `5` cut-out) | Median min-distance error: **`0.68 m`** (`0.27 m` on `pedestrian_crossing`, `0.57 m` on `hard_braking`) · Relative ADE: **`1.35 m`** · Conflict match: **`70.0%`** exact / **`76.7%`** within 1 level |

---

## Tech Stack

- **Backend & Async Pipeline:** Python 3.12, FastAPI, SQLAlchemy, PostgreSQL (JSONB), Celery, Redis
- **ML & Data Processing:** XGBoost, NumPy, Pandas, PyArrow, SciPy, `scenariogeneration`
- **Simulation:** `esmini 3.11.0`, `CARLA 0.9.16`, `ScenarioRunner 0.9.16`, ASAM OpenSCENARIO / OpenDRIVE
- **Frontend:** Next.js 15, React, TypeScript
- **Infrastructure:** Docker Compose

---

## Repository Structure

```text
scenariominer/
├── apps/
│   ├── api/                 # FastAPI backend, Celery workers, core pipeline, tests
│   └── web/                 # Next.js 15 frontend (ingest, events, review queue, library)
├── models/event_filter/     # Trained 3-model XGBoost ensemble & feature metadata
├── ml_labeling/             # Labeling toolkit, HTML reviewer, and training notebook
├── report/                  # Unified 3-tier benchmark report & labeling datasets
├── docs/                    # Architecture, rules, data model, API, OpenDRIVE visual docs
├── scripts/                 # Benchmark runners, road geometry & CARLA diagnostics
└── docker-compose.yml       # Full-stack local orchestration
```

---

## Quick Start

1. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   *(Set `MOCK_PIPELINE=false` and `AV2_VAL_HOST_DIR=/path/to/av2/val` to run on real Argoverse 2 logs; point `CARLA_HOST` / `CARLA_PORT` to a running CARLA 0.9.16 server for 3D review capture.)*

2. **Build and start the stack:**
   ```bash
   docker compose up -d --build
   ```

3. **Access the application:**
   - **Web UI:** `http://localhost:3000`
   - **API Docs (Swagger):** `http://localhost:8000/docs`

4. **Run tests:**
   ```bash
   pytest apps/api/tests -v
   ```

---

## Team & Attribution

Built as a collaborative capstone project (**ADAS-24 — ScenarioMiner**) by the **AI20K Build Phase Cohort 5** team (`Ba Vuong`, `Viet Anh`, `Thanh An`, `Hung`).

- **Personal Focus (Ba Vuong):** CARLA OpenDRIVE integration & ScenarioRunner 0.9.16 edge-case hardening (lane-change fallback, timeout control, actor cleanup), procedural collision-free OpenDRIVE urban scenery, Review Queue UI transition from Town05 to OpenDRIVE, 3-tier simulation fidelity benchmarking (`Log ↔ esmini ↔ CARLA`), and ML dataset labeling.
