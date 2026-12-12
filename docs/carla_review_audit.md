# CARLA review audit — 2026-12-08

## Scope and confirmed defects

Reviewed the common capture/cleanup, dispatcher fingerprint, telemetry evaluation and visual-placement paths, rather than branching fixes by scenario type.

| Defect | Common correction | Regression evidence |
| --- | --- | --- |
| Runner exception masked by the 110 s capture deadline; exit zero could accept a traceback | Monitor bounded log tail before actor acquisition and during capture wait; reject traceback/watchdog even at exit zero | Log classifier, bounded-tail and live-process failure injection |
| Telemetry stop exception skipped destroy and subsequent resources | Attempt each stop/destroy independently, including callback removal; report unconfirmed cleanup to endpoint recovery | Stop/destroy/false-return/callback failure injection |
| Telemetry initialization cleanup failed before recorder assignment | Dedicated cleanup exception marks recovery even without an assigned recorder | Shared capture exception path |
| Fast initialization failure could leave Bg actors | Final ownership scan includes newly introduced Bg actors, preserving existing actors | Existing ownership/cleanup suite; live collision equivalence unverified |
| Camera initialization retry could mask telemetry/paint errors | Acquire recorder/paint/cameras in one non-retried initialization block | Partial camera initialization suite |
| Unbounded log read and process reap | Tail limited to 64 KiB; killed process wait bounded to 10 s | Bounded-tail regression |
| Job fingerprint omitted telemetry code and visual configuration | Include evaluator source, dressing setting and explicit config bytes; unreadable config cannot enqueue | Fingerprint content/density/missing-file regression |
| Every inconclusive evaluation looked the same | Persist reason_code for recorder, initialization, coverage, finite values and time gaps | Initial-velocity regression plus evaluator suite |
| Input snapshot storage failure repeated the queued claim | Finish job as failed and release the unused endpoint before starting any runner | Dispatcher disk-error injection |

API and worker must see the same visual settings and explicit configuration file contents. Mismatch fails fingerprint validation rather than silently using a different renderer configuration. Explicit config is operator-controlled; concurrent file mutation after fingerprint validation remains a limitation.

## Outstanding findings

- Empty LocalPlanner queue now uses upstream braking behavior. Avoiding an exception does **not** establish route completion or trajectory fidelity. Numerical comparison is still required.
- Capture starts after actor discovery. Initial velocity evidence may be missed, and paint RPCs can delay RGB acquisition. Recorder now starts before paint, but there is no deterministic start barrier. Inconclusive must remain inconclusive.
- Debug paint infers line styles from lane position rather than using every source roadMark property. It is illustrative and is not evidence of traffic-marking fidelity. Junction lines are suppressed; road geometry is preserved.
- Dense AV2 intersections still look sparse. Conservative accepted prop counts do not establish better camera-visible scenery. No Town05-quality claim.
- Collision disabling does not preserve RGB/LiDAR/semantic observations. This layer is visualization, not proof of ADAS sensor equivalence.
- Waypoint/disc clearance approximates road footprints; reviewed terrain, land use and complete swept paths remain necessary for arbitrary scenes.
- Full geometry/topology/spawn/trajectory/collision before-after equivalence and GPU memory/FPS benchmarking remain incomplete.

## Verification

Ruff passes across apps/api/scenariominer and apps/api/tests. The targeted CARLA/admission/dispatcher/telemetry suite passes 77 tests (two existing FastAPI startup deprecation warnings). A broader API suite and fresh three-scene server jobs are being checked separately; results below must reflect actual execution, not inference from targeted tests.

Broad suite: 495 passed, 5 skipped, 2 failed because the validation container omitted report/labels and data/demo_xosc. After copying those exact repository fixtures, both failed tests passed on rerun. The subsequent dispatcher snapshot-failure regression also passes (6 dispatcher tests). This is not a claim that one uninterrupted full-suite run passed. Five opt-in PostgreSQL tests were skipped.

Fresh CARLA jobs all rendered successfully: braking 642c518f-c808-44a1-bc2f-21de868f24d3, cut-in b3f0254d-572b-4bbf-aca8-ad3c7c46123a, pedestrian 77ac9564-cfef-4a65-9933-855e7562aab1. Actual physics results: braking warning; cut-in inconclusive INITIAL_VELOCITY_NOT_OBSERVED; pedestrian inconclusive INCOMPLETE_TIME_COVERAGE:Ego. Therefore motion fidelity is not established. No new paired visual-quality/performance evaluation was performed during this audit. Existing screenshots are from the preceding visual probe.
