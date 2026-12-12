# Cut-in theo đường đi thực tế (detector 3.0.0) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay detector cut-in dựa làn của `pipeline_core` bằng detector cut-in theo đường đi thực tế (R43), nâng `DETECTOR_VERSION` lên `3.0.0`, hard braking và pedestrian crossing giữ nguyên.

**Architecture:** Module mới `pipeline_core/cutin_path.py` chứa toàn bộ logic cut-in, port nhánh `merge` từ `scenariominer-probe/scenario_probe/detectors.py` và chạy trên bảng `trk` mà `preprocess_tracks` đã tạo. `detect.process_scenario` gọi module này thay cho `detect_lane_changes` + `detect_cut_ins`. Event trả về giữ hợp đồng cũ, nên `logical.py`, `candidate_filter.py` và `pipeline.py` không đổi.

**Tech Stack:** Python 3.11, numpy, pandas, pytest, ruff.

**Spec:** `docs/rules.md` R43 (và R1a), `docs/superpowers/specs/2026-11-28-cut-in-path-merge-design.md`.

## Global Constraints

- Chạy được trên Python 3.11 (CI), không dùng cú pháp riêng của 3.12+.
- Module trong `pipeline_core` nhận cấu hình qua tham số `cfg`; không đọc biến môi trường, không ghi file.
- Hard braking và pedestrian crossing phải khớp `tests/fixtures/golden_3840ea5e.json` y như trước.
- `DETECTOR_NAME` giữ `av2-rule-detector`; `DETECTOR_VERSION = "3.0.0"`; `GENERATOR_VERSION` không đổi.
- Ngưỡng lấy đúng từ R43: ngoài đường đi `hw + 0,3 m`; nhìn lại 4 s; chồng ngang ≥ 1/3 bề rộng xe hẹp hơn; dịch ngang ≥ `max(1 m; 0,8 × hw)`; THW ≤ 2 s; xe bị chen ≥ 2 m/s; sau khi vào lệch hướng ≤ 20° liên tục ≥ 1 s; xe bị chen giữ quỹ đạo (≤ 0,8 m, từ 2 s trước đến 1 s sau), đổi hướng không quá xe chen 10°, không tự dịch về phía xe chen quá 1 m đồng thời quá mức xe chen + 0,5 m; cả hai xe `category ≥ 1`; cửa sổ event ±1,5 s quanh lúc vào.
- Không tự commit hoặc push nếu người dùng chưa cho phép (CLAUDE.md). Các bước "Commit" chỉ làm khi đã được cho phép.
- `ruff check apps/api` và `MPLBACKEND=Agg pytest apps/api/tests` phải xanh trước khi báo xong.

## Review Focus

- Cut-in sát đầu hoặc cuối scene: `t_start`/`t_end` phải kẹp trong `[0, LAST_FRAME]`, không âm. Test ở Task 1 (`test_window_clamped_at_scene_start`).
- Track AV2 bị đứt frame (thiếu timestep giữa chừng): cặp đó bị bỏ qua, không được ném lỗi. Test ở Task 1 (`test_gappy_track_is_skipped_without_error`).
- Đường cong: xe chen đổi làn trên cung tròn vẫn phải bắt được, vì không còn dùng làn. Test ở Task 1 (`test_lane_change_on_curve_is_cut_in`).
- Xe chen nhanh hơn xe bị chen (không thu hẹp khoảng cách): `ttc_at_cut_in = inf`, và `pipeline._json_safe` đã xử lý inf. Test ở Task 1 (`test_ttc_is_inf_when_not_closing`).
- Một xe chen vào trước hai xe liên tiếp: mỗi cặp một event (R43). Không test riêng; ghi số lượng ở bước đo của Task 3.

---

### Task 1: Module `cutin_path` và test trên quỹ đạo tổng hợp

**Files:**
- Create: `apps/api/scenariominer/pipeline_core/cutin_path.py`
- Modify: `apps/api/scenariominer/pipeline_core/detect.py:17-49` (chỉ thêm khóa vào `DETECTOR_CFG`, chưa xóa gì)
- Test: `apps/api/tests/test_cutin_path.py`

**Interfaces:**
- Consumes: bảng `trk` dạng đầu ra của `preprocess_tracks` + `trk["track_id"].astype(str)`, với các cột `track_id`, `object_type`, `category`, `timestep`, `x`, `y`, `heading`, `speed_rep`, `accel_implausible`.
- Produces: `detect_cut_ins_path(trk: pd.DataFrame, cfg: Mapping) -> list[dict]`. Mỗi dict có đúng các khóa: `event_type="cut_in"`, `actor_id` (xe chen, str), `other_id` (xe bị chen, str), `t_start`, `t_end` (int frame, kẹp trong `[0, cfg["LAST_FRAME"]]`), `duration = (t_end - t_start) * cfg["DT"]`, `side` (`"left"`/`"right"`, phía xe chen đi vào, nhìn từ xe bị chen), `from_lane=None`, `to_lane=None`, `follower_is_ego` (`other_id == "AV"`), `near_edge` (cùng công thức `detect.near_edge`), `gap_at_cut_in` (khoảng hở cản–cản lúc vào, m), `lateral_offset_initial` (lệch ngang có dấu lúc bắt đầu tiếp cận, trái +, m), `v_cutter`, `v_follower` (`speed_rep` lúc vào, m/s), `ttc_at_cut_in` (`gap / (v_follower − v_cutter·cos(lệch hướng))` nếu mẫu số > 0,1, ngược lại `inf`).
- Khóa mới trong `DETECTOR_CFG`: `CI_PAIR_LON_MIN=-15.0`, `CI_PAIR_LON_MAX=60.0`, `CI_PAIR_LAT=15.0`, `CI_NEAR_LAT=4.0`, `CI_FOLLOWER_V_MIN=2.0`, `CI_CUTTER_V_MIN=1.0`, `CI_LOOKBACK=40`, `CI_HORIZON=70`, `CI_EXT=80.0`, `CI_OUT_M=0.3`, `CI_IN_FRAC=1/3`, `CI_MOVE=1.0`, `CI_MOVE_FRAC=0.8`, `CI_THW=2.0`, `CI_ALIGN_DEG=20.0`, `CI_AFTER=10`, `CI_PRE=20`, `CI_SUBJ_DEV=0.8`, `CI_TURN_MARGIN_DEG=10.0`, `CI_SUBJ_TOW=1.0`, `CI_ATTR_MARGIN=0.5`, `CI_WINDOW=15`, `VEH_DIMS={"vehicle": [4.6, 1.9], "bus": [11.0, 2.6], "motorcyclist": [2.0, 0.8]}` (dài, rộng; m). Góc ghi bằng độ để `config_snapshot` dễ đọc.

- [ ] **Step 1: Viết test thất bại**

Tạo helper `make_trk(tracks)` trong file test, dựng `trk` cho frame 0..109 từ hàm vị trí `(x(t), y(t))` của từng xe: `heading = atan2(dy, dx)` theo sai phân, `speed_rep = hypot(dx, dy)/0,1`, `accel_implausible=False`, `object_type="vehicle"`, `category=2`, trừ khi test ghi khác. Kịch bản gốc: xe bị chen `F` chạy `x = 10t, y = 0`; xe chen `C` chạy `x = 15 + 10t`, `y = 3,5` tới t = 3 s, rồi giảm theo nửa chu kỳ cos về 0 trong 3–5 s, sau đó giữ 0.

```python
def test_lane_change_ahead_is_cut_in():
    ev = detect_cut_ins_path(make_trk(base_scene()), DETECTOR_CFG)
    assert len(ev) == 1
    e = ev[0]
    assert (e["actor_id"], e["other_id"], e["side"]) == ("C", "F", "left")
    assert 30 <= e["t_start"] + 15 <= 50 and e["t_end"] - e["t_start"] == 30
    assert e["gap_at_cut_in"] == pytest.approx(10.4, abs=0.6)
    assert e["v_cutter"] == pytest.approx(10, abs=0.3) and e["follower_is_ego"] is False
    assert e["from_lane"] is None and e["to_lane"] is None

def test_right_side_sets_side_right()                 # C bắt đầu y = −3,5 -> side == "right"
def test_fragment_cutter_ignored()                    # C category=0 -> []
def test_fragment_follower_ignored()                  # F category=0 -> []
def test_follower_changing_lane_is_not_cut_in()       # C giữ y=3,5; F đổi làn 0 -> 3,5 sau C -> []
def test_far_gap_is_not_cut_in()                      # C bắt đầu x = 40 + 10t (THW ≈ 3,5 s) -> []
def test_slow_follower_is_not_cut_in()                # cả hai 1,5 m/s, C cách 6 m -> []
def test_perpendicular_crossing_is_not_cut_in()       # C chạy theo +y cắt ngang trước F (x = 25) -> []
def test_enter_and_leave_same_side_is_not_cut_in()    # C vào y=0 giữ 0,6 s rồi quay lại 3,5 -> []
def test_follower_id_av_sets_follower_is_ego()        # F đổi tên "AV" -> follower_is_ego is True
def test_lane_change_on_curve_is_cut_in()             # cả hai trên cung tròn R = 60 m, C từ R = 63,5 vào R = 60 phía trước -> 1 event
def test_window_clamped_at_scene_start()              # C vào đường đi quanh frame 10 -> t_start == 0, near_edge is True
def test_gappy_track_is_skipped_without_error()       # xóa frame 50–52 của F -> không ném lỗi, trả list
def test_ttc_is_inf_when_not_closing()                # C chạy 12 m/s, F 10 m/s -> ttc_at_cut_in == inf
```

- [ ] **Step 2: Chạy test để thấy thất bại**

Run: `MPLBACKEND=Agg pytest apps/api/tests/test_cutin_path.py -v`
Expected: FAIL với `ModuleNotFoundError: scenariominer.pipeline_core.cutin_path`

- [ ] **Step 3: Viết `detect_cut_ins_path(trk, cfg) -> list[dict]` trong `cutin_path.py` và thêm các khóa `CI_*`, `VEH_DIMS` vào `DETECTOR_CFG`**

Port `_pairs`, `_fit_dev`, `_project_many`, `_Track`, `_cut_in_check`, `cut_in` từ `scenariominer-probe/scenario_probe/detectors.py` (dòng 33–61, 121–325), với các khác biệt sau:
- Đổi tên cột: `aid→track_id`, `f→timestep`, `v→speed_rep`, `yaw→heading`, `ok→~accel_implausible`, `type→object_type`; xe cơ giới là `object_type ∈ cfg["VEH_TYPES"]`.
- Chỉ xét xe có `category ≥ 1`, cho cả hai vai.
- Dài/rộng lấy từ `cfg["VEH_DIMS"][object_type]`.
- Chỉ giữ nhánh `merge`. Không đạt `merge` thì loại; không sinh `cross` hoặc `enter`.
- Ngưỡng đọc từ `cfg` (đổi độ sang radian trong hàm), không dùng hằng module.
- Không import `detect.py` để tránh vòng import; định nghĩa `_wrap` cục bộ.
- Output đúng khóa ở Interfaces. Lúc vào là `J`, lúc bắt đầu tiếp cận là `i` như bản probe: `t_start = max(K[J] − CI_WINDOW, 0)`, `t_end = min(K[J] + CI_WINDOW, LAST_FRAME)`.

- [ ] **Step 4: Chạy test để thấy qua**

Run: `MPLBACKEND=Agg pytest apps/api/tests/test_cutin_path.py -v`
Expected: 14 passed

- [ ] **Step 5: Commit (nếu đã được cho phép)**

```bash
git add apps/api/scenariominer/pipeline_core/cutin_path.py apps/api/scenariominer/pipeline_core/detect.py apps/api/tests/test_cutin_path.py
git commit -m "feat(detect): detector cut-in theo duong di thuc te (R43)"
```

---

### Task 2: Thay detector cut-in trong `process_scenario`, nâng phiên bản

**Files:**
- Modify: `apps/api/scenariominer/pipeline_core/detect.py` (`process_scenario` dòng 438–463; xóa `detect_lane_changes`, `detect_cut_ins`, `lane_change_side`, `mode_filter` nếu `grep` cho thấy không còn chỗ nào dùng; xóa khóa `LC_STABLE`, `LC_PRE`, `LC_MIN_LAT`, `LC_WINDOW`, `CUTIN_GAP_MAX`, `CUTIN_LAT_ALIGNED`, `CUTIN_LAT0_MAX` khỏi `DETECTOR_CFG`)
- Modify: `apps/api/scenariominer/pipeline_core/__init__.py:1-9` (`DETECTOR_VERSION = "3.0.0"`, docstring nhắc R43)
- Modify: `apps/api/tests/test_pipeline_core.py:39-55`, `apps/api/tests/test_real_pipeline.py:40-48`
- Modify: `apps/api/tests/fixtures/README.md` (ghi: phần cut-in của golden là mốc 2.0.0, test 3.0.0 không so phần đó)

**Interfaces:**
- Consumes: `detect_cut_ins_path(trk, cfg)` từ Task 1.
- Produces: `process_scenario(...)` giữ chữ ký cũ; `SceneResult.stats` chỉ còn `n_tracks` (bỏ `n_lane_changes`). Thứ tự event giữ: cut-in → hard braking → pedestrian crossing.

- [ ] **Step 1: Sửa test fixture cho hành vi 3.0.0 (thất bại trước khi sửa code)**

Trong `test_pipeline_core.py`:
- `test_detector_matches_golden` và `test_logical_matches_golden`: chỉ so các event có `event_type != "cut_in"` (lọc cả hai danh sách rồi `zip`).
- Xóa dòng `assert sr.stats["n_lane_changes"] == 0`.
- Thêm test:

```python
def test_fixture_cut_in_v3(scene):
    cuts = [e for e in scene.events if e["event_type"] == "cut_in"]
    assert len(cuts) == 1
    c = cuts[0]
    assert (c["actor_id"], c["other_id"], c["side"]) == ("83816", "AV", "left")
    assert c["follower_is_ego"] is True and c["near_edge"] is True
    assert 0 <= c["t_start"] <= 8 and 25 <= c["t_end"] <= 38
```

Trong `test_real_pipeline.py`: kỳ vọng `detector_version == "3.0.0"`; thay `(cut_in.start_time, cut_in.end_time) == (0.1, 3.1)` bằng `0.0 <= cut_in.start_time <= 0.8 and cut_in.end_time - cut_in.start_time <= 3.0 + 1e-9`. `test_tags_follow_scenario_library` giữ nguyên.

- [ ] **Step 2: Chạy test để thấy thất bại**

Run: `MPLBACKEND=Agg pytest apps/api/tests/test_pipeline_core.py apps/api/tests/test_real_pipeline.py -v`
Expected: FAIL ở `test_fixture_cut_in_v3` (vẫn ra event dựa làn `t_start = 1`) và ở `detector_version`.

- [ ] **Step 3: Nối `detect_cut_ins_path` vào `process_scenario`, xóa code và khóa dựa làn, đặt `DETECTOR_VERSION = "3.0.0"`**

- [ ] **Step 4: Chạy toàn bộ test API**

Run: `MPLBACKEND=Agg pytest apps/api/tests -q`
Expected: tất cả qua (mốc trước khi sửa: 130 passed, 3 skipped; cộng 15 test mới). Nếu `test_tags_follow_scenario_library` hỏng, điều tra bằng superpowers:systematic-debugging, không sửa kỳ vọng cho khớp.

- [ ] **Step 5: Commit (nếu đã được cho phép)**

```bash
git add apps/api/scenariominer/pipeline_core apps/api/tests
git commit -m "feat(detect): thay cut-in dua lan bang cut-in theo duong di, detector 3.0.0"
```

---

### Task 3: Lint, đo trên mẫu val, chuẩn bị mẫu gán nhãn R23a

**Files:**
- Modify: `apps/api/scenariominer/pipeline_core/variants.py:3`, `apps/api/tests/test_variants.py:1` (lỗi I001 có từ trước, sửa bằng `ruff --fix`)
- Create: `report/labels/av2_val_cutin_v3_sample.csv` (40 ứng viên cut-in 3.0.0 để người gán nhãn; cột như `av2_val_reviewed_predictions_v2.csv`, `human_label` để trống)

**Interfaces:**
- Consumes: `process_scenario` 3.0.0 từ Task 2.
- Produces: số liệu đo để người dùng ghi vào `report/` sau khi gán nhãn; file mẫu 40 ca.

- [ ] **Step 1: Sửa lint**

Run: `ruff check apps/api --fix && ruff check apps/api`
Expected: `All checks passed!`

- [ ] **Step 2: Đo trên 3.000 scene val**

Viết script tạm trong scratchpad (không commit). Script lấy `random.seed(42); random.sample(sorted(<tên thư mục Data/val>), 3000)`, chạy `process_scenario(..., event_types=["cut_in"])` và đếm số event, số scene có event, số cặp mà một xe chen vào trước từ hai xe trở lên.
Expected: `DETECTOR_VERSION` 2.0.0 cho 25 event trên mẫu này; 3.0.0 cho vào khoảng 150–300 event. Nếu lệch xa khoảng này, dừng lại và báo người dùng trước khi đi tiếp.

- [ ] **Step 3: Xuất mẫu 40 ca để gán nhãn (R23a)**

Lấy ngẫu nhiên 40 event (`random_state=42`) từ kết quả Step 2, ghi `report/labels/av2_val_cutin_v3_sample.csv` với các cột `event_id, scene_id, event_type, track_ids, start_time, end_time, near_edge, detector_version, human_label` (`track_ids = "<xe chen>;<xe bị chen>"`, thời gian bằng giây).

- [ ] **Step 4: Chạy kiểm tra cuối**

Run: `ruff check apps/api && MPLBACKEND=Agg pytest apps/api/tests -q && make test && make lint`
Expected: tất cả xanh.

- [ ] **Step 5: Commit (nếu đã được cho phép) và báo người dùng**

```bash
git add apps/api/scenariominer/pipeline_core/variants.py apps/api/tests/test_variants.py report/labels/av2_val_cutin_v3_sample.csv
git commit -m "chore: sua thu tu import; mau 40 ca cut-in 3.0.0 de gan nhan"
```

Báo người dùng: số đo ở Step 2. Hỏi họ muốn sửa `CLAUDE.md` thế nào, vì bản ở máy họ đang `skip-worktree`, còn bản của nhóm trên `main` vẫn ghi "detector luật v2". Nhắc rằng precision cut-in 3.0.0 chỉ được báo sau khi họ gán nhãn file mẫu.
