# Phát lại mô phỏng esmini trên web — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lưu quỹ đạo esmini mỗi lần chạy, phát lại 2D (kiểu hình AV2, có vệt lịch sử) trên trang chi tiết kịch bản, và cho tải kịch bản `.zip` chạy được ngay ở mọi trạng thái.

**Architecture:** `pipeline_core` chuyển bảng `dat2csv` thành `trajectory` (dict) trong `SimulationOutcome`; worker và route `validate` ghi `trajectory.json` cạnh `scenario.xosc`. API thêm `GET /scenarios/{id}/trajectory` và `GET /scenarios/{id}/download` (zip). Web thêm component `SimReplay.tsx` (SVG + requestAnimationFrame) thay ô TOP VIEW tĩnh.

**Tech Stack:** FastAPI, SQLAlchemy, pandas, pytest (Python 3.12); Next.js 15 / React 19, TypeScript, không thêm thư viện.

**Spec:** `docs/superpowers/specs/2026-11-21-esmini-replay-web-design.md`

## Global Constraints

- Nhánh `feat/pipeline-tags-val-data` (PR #9). Không push/merge khi người dùng chưa yêu cầu.
- Quỹ đạo là **kết quả esmini**; web không tự nội suy chuyển động từ tham số.
- Không trả đường dẫn tuyệt đối trong response/log (R27); mọi file đọc/ghi phải nằm dưới `STORAGE_ROOT` (kiểm `resolve().is_relative_to`).
- Run mock: không có quỹ đạo, không tải zip (404 `MOCK_RUN`); UI giữ nhãn mock.
- Thư viện (`/library/.../download`) giữ điều kiện cũ: `approved` + `sim_status=passed` + không mock.
- Tên file trong zip: `{code}.xosc` và `straight_road.xodr` (đúng `LogicFile` trong `.xosc`).
- Web: không thêm dependency; component riêng `apps/web/app/SimReplay.tsx`.
- Kiểm tra cuối: `ruff check apps/api src/ tests/`, `pytest tests/`, `pytest apps/api/tests` (với `ESMINI_BIN=D:/P-055/tools/esmini/bin/esmini.exe`), `npm run build` (hoặc `docker compose build web`).

## Review Focus

1. esmini chạy nhưng không đạt (mô phỏng ngắn hơn thời lượng) → vẫn lưu quỹ đạo phần đã chạy để xem lỗi ở đâu; UI hiện trạng thái esmini cạnh hình. Chỉ xóa `trajectory.json` khi lần chạy không cho ra bảng mô phỏng (tránh hiện quỹ đạo cũ). *Quyết định của plan, diễn giải câu "chạy thử thất bại thì xóa" trong spec.* → test ở Task 2.
2. Kịch bản tạo trước thay đổi (256 ca val) chưa có quỹ đạo → 404 `NO_TRAJECTORY`, UI hiện hướng dẫn bấm *Chạy thử*, không lỗi trang. → test ở Task 3.
3. Người đi bộ đi ngang tới ±25 m so với làn ego → khung nhìn phải chứa toàn bộ quỹ đạo theo trục ngang, không cắt mất. → Task 5 (kiểm tay trên ca pedestrian).
4. Đổi kịch bản khi đang Play → dừng phát, về t=0, bỏ response cũ về muộn. → Task 5.
5. `xosc_key` trỏ ra ngoài storage / file thiếu → 404 `ARTIFACT_NOT_FOUND`, không đọc file ngoài root. → test ở Task 4.

---

### Task 1: Quỹ đạo esmini trong `pipeline_core`

**Files:**
- Modify: `apps/api/scenariominer/pipeline_core/simulate.py` (thêm hàm)
- Modify: `apps/api/scenariominer/pipeline_core/generate.py` (`SimulationOutcome`, `simulate_file`)
- Test: `apps/api/tests/test_pipeline_core.py`

**Interfaces:**
- Produces: `sim_to_trajectory(sim: pd.DataFrame, actor_kind: str) -> dict` trả
  `{"dt": float, "duration": float, "actor_kind": "car"|"pedestrian", "entities": {"Ego": {"t": [...], "x": [...], "y": [...], "h": [...], "speed": [...]}, "Actor": {...}}}` (số làm tròn 3 chữ số, sắp theo `t`; `dt` = bước thời gian nhỏ nhất của Ego; `duration` = `t` lớn nhất).
- Produces: `SimulationOutcome.trajectory: dict | None = None`. `simulate_file` gán khi `r["sim"] is not None` (kể cả `sim_ok=False`); `actor_kind="pedestrian"` khi `logical["event_type"]=="pedestrian_crossing"`, ngược lại `"car"`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_sim_to_trajectory_shapes_entities():
    from scenariominer.pipeline_core.simulate import sim_to_trajectory
    sim = _sim([(0.05, 1.0, -1.75, 10.0), (0.0, 0.0, -1.75, 10.0)],
               [(0.0, 30.0, -5.25, 8.0), (0.05, 30.4, -5.2, 8.0)])
    tr = sim_to_trajectory(sim, "car")
    assert tr["actor_kind"] == "car" and tr["dt"] == 0.05 and tr["duration"] == 0.05
    assert tr["entities"]["Ego"]["t"] == [0.0, 0.05]          # đã sắp theo thời gian
    assert tr["entities"]["Ego"]["x"] == [0.0, 1.0]
    assert set(tr["entities"]["Actor"]) == {"t", "x", "y", "h", "speed"}
    json.dumps(tr, allow_nan=False)


def test_generate_with_esmini_keeps_trajectory(logicals, esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    for p in logicals:
        tr = generate_and_simulate(p, esmini_path).simulation.trajectory
        assert tr is not None and set(tr["entities"]) == {"Ego", "Actor"}
        assert tr["duration"] == pytest.approx(p["duration"], abs=0.2)
        assert tr["actor_kind"] == ("pedestrian" if p["event_type"] == "pedestrian_crossing" else "car")


def test_generate_without_esmini_has_no_trajectory(logicals):
    assert generate_and_simulate(logicals[0], esmini=None).simulation.trajectory is None
```
(`_sim` đã có trong file; thêm `import json` đầu file.)

- [ ] **Step 2: Chạy, thấy hỏng**

Run: `cd apps/api && ESMINI_BIN=D:/P-055/tools/esmini/bin/esmini.exe ../../.venv/Scripts/python.exe -m pytest tests/test_pipeline_core.py -k "trajectory" -q`
Expected: FAIL (`ImportError: sim_to_trajectory` / thuộc tính `trajectory` không tồn tại).

- [ ] **Step 3: Cài `sim_to_trajectory` và trường `trajectory`** theo Interfaces; trong `simulate_file` gán cạnh chỗ tính `conflict_level`.

- [ ] **Step 4: Chạy lại, thấy qua** — cùng lệnh, Expected: 3 passed. Rồi chạy cả `tests/` của `apps/api`: không test nào hỏng.

- [ ] **Step 5: Commit**

```bash
git add apps/api/scenariominer/pipeline_core/simulate.py apps/api/scenariominer/pipeline_core/generate.py apps/api/tests/test_pipeline_core.py
git commit -m "feat(api): giu quy dao esmini (sim_to_trajectory) trong SimulationOutcome"
```

### Task 2: Lưu `trajectory.json` ở worker và nút *Chạy thử*

**Files:**
- Modify: `apps/api/scenariominer/pipeline.py` (`iter_artifacts`)
- Modify: `apps/api/scenariominer/main.py` (`validate_scenario`, quanh dòng 234-274)
- Modify: `docs/rules.md` (R12), `docs/data_model.md` (artifact `trajectory.json`, trường `simulation.trajectory`)
- Test: `apps/api/tests/test_worker_api.py`

**Interfaces:**
- Consumes: `SimulationOutcome.trajectory` (Task 1).
- Produces: hằng `TRAJECTORY_FILE = "trajectory.json"` trong `pipeline.py`; file nằm cùng thư mục `scenario.xosc` (`scenarios/<scenario_id>/trajectory.json`). `iter_artifacts` yield `(TRAJECTORY_FILE, json.dumps(trajectory, allow_nan=False))` khi có.
- `validate_scenario`: `out.trajectory` có → ghi đè file; `None` → xóa file nếu đang có (`unlink(missing_ok=True)`).

- [ ] **Step 1: Viết test hỏng** (dùng `monkeypatch`, không cần esmini)

```python
TRAJ = {"dt": 0.05, "duration": 0.05, "actor_kind": "car",
        "entities": {"Ego": {"t": [0.0, 0.05], "x": [0, 1], "y": [0, 0], "h": [0, 0], "speed": [10, 10]},
                     "Actor": {"t": [0.0, 0.05], "x": [30, 30], "y": [3.5, 3.5], "h": [0, 0], "speed": [0, 0]}}}

def test_worker_stores_trajectory(monkeypatch, no_esmini):
    from scenariominer.pipeline_core import generate
    real = generate.simulate_file
    def fake(path, logical, esmini, cfg=generate.GENERATOR_CFG):
        out = real(path, logical, None, cfg); out.trajectory = TRAJ; return out
    monkeypatch.setattr(generate, "simulate_file", fake)
    run_id = _new_run(is_mock=False, event_types=("hard_braking",))
    worker.process_run(run_id)
    s = SessionLocal().query(Scenario).filter_by(run_id=run_id).one()
    f = STORAGE_ROOT / Path(s.xosc_key).with_name("trajectory.json")
    assert json.loads(f.read_text(encoding="utf-8")) == TRAJ


@pytest.mark.parametrize("new_traj,exists_after", [(TRAJ, True), (None, False)])
def test_validate_writes_or_clears_trajectory(monkeypatch, no_esmini, new_traj, exists_after):
    from scenariominer.pipeline_core.generate import SimulationOutcome
    run_id = _new_run(is_mock=False, event_types=("hard_braking",))
    worker.process_run(run_id)
    s = SessionLocal().query(Scenario).filter_by(run_id=run_id).one()
    f = STORAGE_ROOT / Path(s.xosc_key).with_name("trajectory.json")
    f.write_text("{\"old\": true}", encoding="utf-8")
    monkeypatch.setattr(main, "revalidate", lambda *a: SimulationOutcome(
        xml_status="valid", sim_status="passed" if new_traj else "failed", trajectory=new_traj))
    r = TestClient(main.app).post(f"/api/v1/scenarios/{s.id}/validate", headers=ENGINEER)
    assert r.status_code == 202 and f.exists() is exists_after
    if exists_after:
        assert json.loads(f.read_text(encoding="utf-8")) == TRAJ
```

- [ ] **Step 2: Chạy, thấy hỏng** — `pytest tests/test_worker_api.py -k trajectory -q` → FAIL (file không tồn tại / vẫn là `{"old": true}`).

- [ ] **Step 3: Cài** theo Interfaces. Lưu ý `pipeline_core.generate` gọi `simulate_file` qua tên module-level trong `generate_and_simulate`, nên monkeypatch `generate.simulate_file` có tác dụng.

- [ ] **Step 4: Cập nhật docs** — R12 thêm "và quỹ đạo mô phỏng (`trajectory.json`); lần chạy không cho ra bảng mô phỏng thì xóa quỹ đạo cũ". `data_model.md`: thêm `trajectory` vào bảng `simulation` của `PipelineEvent` và liệt kê `trajectory.json` trong các file worker lưu dưới `scenarios/<scenario_id>/`.

- [ ] **Step 5: Chạy lại** — `pytest tests -q` (apps/api) → tất cả pass.

- [ ] **Step 6: Commit**

```bash
git add apps/api/scenariominer/pipeline.py apps/api/scenariominer/main.py apps/api/tests/test_worker_api.py docs/rules.md docs/data_model.md
git commit -m "feat(api): luu trajectory.json khi chay pipeline va chay thu esmini"
```

### Task 3: API `GET /api/v1/scenarios/{id}/trajectory`

**Files:**
- Modify: `apps/api/scenariominer/main.py`
- Modify: `docs/api.md`, `docs/error_flows.md`
- Test: `apps/api/tests/test_worker_api.py`

**Interfaces:**
- Consumes: `TRAJECTORY_FILE` (Task 2); `logical.json` cạnh `.xosc` (có `log_t`, `log_rel`, `event_type`).
- Produces (mọi vai trò đăng nhập, `current_user`): 200
  `{"scenario_id", "event_type", "sim_status", "ego_is_proxy": bool|null, "curved": "duong_cong" in tags, "road": {"lane_width": 3.5, "lanes_per_side": 2, "length": 1500.0}, "trajectory": <Task 1 dict>, "log": {"t": [...], "rel": [[lon, lat], ...]} | null}`.
  `road` lấy từ `GENERATOR_CFG` (`LANE_W`, `ROAD_LEN`). `log` = null nếu thiếu/hỏng `logical.json`.
  Lỗi: scenario không có → 404 `"Scenario not found"` (giống route khác); Run mock → 404 `{"code":"MOCK_RUN","message":"Run mock không có mô phỏng esmini."}`; thiếu file → 404 `{"code":"NO_TRAJECTORY","message":"Chưa có mô phỏng. Bấm Chạy thử trong esmini để xem."}`.

- [ ] **Step 1: Viết test hỏng**: (a) sau `test_worker_stores_trajectory`-style setup, GET trả 200, `trajectory == TRAJ`, `log["t"]` khớp `logical.json`, `road["lane_width"] == 3.5`, `str(STORAGE_ROOT) not in r.text` (không lộ đường dẫn, R27); (b) xóa file → 404 và `r.json()["detail"]["code"] == "NO_TRAJECTORY"`; (c) Run mock (`_new_run(is_mock=True)` + `no_esmini`) → 404 `MOCK_RUN`; (d) id không tồn tại → 404.
- [ ] **Step 2: Chạy, thấy hỏng** (`-k trajectory_endpoint`) → 404 Not Found của FastAPI ở case (a).
- [ ] **Step 3: Cài route** ngay sau `get_scenario`; dùng lại cách resolve `STORAGE_ROOT / s.xosc_key` + kiểm `is_relative_to` như `validate_scenario`.
- [ ] **Step 4: Docs** — `api.md`: mục mới `GET /scenarios/{id}/trajectory` (payload trên); `error_flows.md`: 2 dòng `NO_TRAJECTORY`, `MOCK_RUN` (404, thông điệp như trên).
- [ ] **Step 5: Chạy lại** → pass; **Step 6: Commit** `feat(api): route lay quy dao esmini cua scenario`.

### Task 4: Tải kịch bản `.zip` (bản làm việc + thư viện)

**Files:**
- Modify: `apps/api/scenariominer/main.py` (helper + route mới + `download` thư viện)
- Modify: `docs/rules.md` (R20), `docs/api.md`
- Test: `apps/api/tests/test_worker_api.py`

**Interfaces:**
- Produces: `scenario_zip(s: Scenario) -> tuple[bytes, str]` (nội dung zip, tên file). Zip gồm `{code}.xosc` (nội dung `scenario.xosc`) và `straight_road.xodr` (nếu có `xodr_key`). Tên: `{code}_{trạng thái}.zip` với trạng thái `draft|changes_requested→ban-nhap`, `submitted→cho-duyet`, `approved→da-duyet`, `rejected→tu-choi`; thêm `_esmini-chua-dat` khi `sim_status != "passed"`.
- Route `GET /api/v1/scenarios/{id}/download` (mọi vai trò): Run mock → 404 `MOCK_RUN`; thiếu/ngoài storage `.xosc` → 404 `ARTIFACT_NOT_FOUND` (thông điệp hiện có); trả `Response(content, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})`.
- `download` thư viện: `file: Literal["xosc","xodr","zip"]`; `zip` dùng `scenario_zip`, điều kiện approved+passed giữ nguyên.

- [ ] **Step 1: Viết test hỏng**: (a) scenario draft của Run thật (không esmini → `sim_status=unknown`): 200, header filename `SCN-...-001_ban-nhap_esmini-chua-dat.zip`, `zipfile.ZipFile(io.BytesIO(r.content)).namelist() == [f"{code}.xosc", "straight_road.xodr"]`, và `'filepath="straight_road.xodr"'` có trong nội dung `.xosc`; (b) cùng scenario qua `/library/{id}/download?file=zip` → 403 (chưa duyệt); (c) Run mock → 404 `MOCK_RUN`; (d) đặt `s.xosc_key = "../../outside.xosc"` → 404 `ARTIFACT_NOT_FOUND`.
- [ ] **Step 2: Chạy, thấy hỏng**; **Step 3: Cài** theo Interfaces (dùng `zipfile` + `io.BytesIO`, không ghi file tạm).
- [ ] **Step 4: Docs** — R20 thêm câu: "Bản làm việc (mọi trạng thái, Run thật) tải được ở trang chi tiết dưới dạng `.zip`, tên file ghi trạng thái; đây không phải bộ kiểm thử chính thức." `api.md`: mục `GET /scenarios/{id}/download`, thêm `file=zip` cho thư viện.
- [ ] **Step 5: Chạy lại** `pytest tests -q` + `ruff check apps/api` → sạch; **Step 6: Commit** `feat(api): tai kich ban .zip (xosc + straight_road.xodr) o moi trang thai`.

### Task 5: Component `SimReplay` và tích hợp trang web

**Files:**
- Create: `apps/web/app/SimReplay.tsx`
- Modify: `apps/web/app/page.tsx` (thay `<div className="trajectory">…</div>` ở trang Sự kiện và Hàng duyệt; nút tải zip)
- Modify: `apps/web/app/globals.css` (style khung, điều khiển)

**Interfaces:**
- Consumes: route Task 3, Task 4.
- Produces: `export default function SimReplay(props: {scenarioId: string; reloadKey: string; request: (url: string) => Promise<any>; isMock: boolean})`. `reloadKey` = `` `${id}|${sim_status}|${rmse_longitudinal}` `` để tải lại sau *Chạy thử*.

Quy tắc hiển thị (từ spec, người dùng chọn):
- Nền: lề trắng; mặt đường xám `#bdbdbd` cho 2 làn mỗi chiều (y ∈ [−2·LW, 2·LW]); vạch làn trắng mảnh (đứt giữa các làn cùng chiều, liền ở tim đường và mép).
- Ego: hộp bo góc 4,5 × 1,8 m màu xanh lá `#3fa34d`, viền đậm; Actor xe: cam `#e8743b`; người đi bộ: hình tròn/biểu tượng tím `#6b3fa0` cỡ 0,6 m. Xoay theo `h` (radian, y hướng lên — lật trục y khi vẽ SVG).
- **Vệt lịch sử**: polyline các điểm trong `[t−3 s, t]`, cùng màu đối tượng, chia ≥ 10 đoạn opacity tăng dần từ 0,05 (cũ) tới 0,6 (mới).
- Khung nhìn: rộng 80 m theo trục x, tâm = x của ego + 15 m; trục y bao toàn bộ y của mọi đối tượng trong cả mô phỏng (tối thiểu ±9 m) + lề 2 m — tính một lần khi tải dữ liệu (Review Focus 3).
- Chồng log (checkbox "Quỹ đạo log", mặc định tắt): điểm actor theo log = ego mô phỏng tại `t` gần nhất + `rel[i]`; vẽ đường nét đứt màu actor + chấm tại thời điểm hiện tại.
- Điều khiển: ▶/⏸, thanh trượt 0…duration bước `dt`, chữ `t / duration s`, tốc độ ego/actor (m/s) và khoảng cách tâm (m) tại `t`. Phát bằng `requestAnimationFrame`, tốc độ thật 1×, tới cuối thì dừng.
- Nhãn: luôn "Đường thẳng mẫu esmini"; "Ego: xe minh họa" khi `ego_is_proxy`; cảnh báo "Sự kiện thật trên đường cong — đường thẳng tái hiện kém" khi `curved`; huy hiệu `sim_status`.
- Trạng thái: đang tải; `NO_TRAJECTORY` → khung trống + thông điệp API; `isMock` → không gọi API, giữ chữ "MOCK — không có mô phỏng esmini".
- Đổi `scenarioId`: dừng phát, `t=0`, bỏ response cũ (cờ `active` trong effect) (Review Focus 4).
- `page.tsx`: hàm `downloadZip(id)` gọi `${API}/scenarios/${id}/download`, tên file lấy từ header `Content-Disposition`; nút "⬇ Tải kịch bản (.zip)" cạnh hình khi `!chosen.is_mock`, kèm chữ nhỏ "bản nháp — chưa duyệt" khi `status !== "approved"`. Nút thư viện giữ nguyên.

- [ ] **Step 1: Viết `SimReplay.tsx`** theo quy tắc trên.
- [ ] **Step 2: Tích hợp vào `page.tsx`** (2 chỗ ô trajectory + nút zip) và CSS.
- [ ] **Step 3: Build** — `cd apps/web && npm run build` (nếu chưa có `node_modules`: `docker compose -p p-055 build web`). Expected: build thành công, không lỗi TypeScript.
- [ ] **Step 4: Commit** `feat(web): phat lai mo phong esmini (SimReplay) va nut tai .zip`.

### Task 6: Kiểm tra đầu-cuối trên stack Docker

- [ ] **Step 1:** `docker compose -p p-055 up --build -d`; `curl localhost:8000/health` → `pipeline_mode: real`.
- [ ] **Step 2:** Tạo Run `av2_val`, 50 scene qua API (như web). Chờ `succeeded`. Với một scenario mỗi loại: `GET /scenarios/{id}/trajectory` → 200, có `Ego`/`Actor`.
- [ ] **Step 3:** `GET /scenarios/{id}/download` → giải nén vào thư mục tạm, chạy `tools/esmini/bin/esmini.exe --headless --osc <code>.xosc` → exit 0.
- [ ] **Step 4:** Một scenario của Run val cũ (trước thay đổi) → 404 `NO_TRAJECTORY`; `POST /validate` rồi GET lại → 200.
- [ ] **Step 5:** Mở web (localhost:3000), xem ca cut-in và pedestrian: xe chạy, vệt lịch sử, người đi bộ không bị cắt khung, chồng log bật/tắt được. (Nếu không có trình duyệt tự động: báo người dùng kiểm tay.)
- [ ] **Step 6:** `ruff check apps/api src/ tests/`, `pytest tests/`, `pytest apps/api/tests` (có `ESMINI_BIN`) → xanh; `/code-review`; push nhánh PR #9 **chỉ khi người dùng đồng ý**.
