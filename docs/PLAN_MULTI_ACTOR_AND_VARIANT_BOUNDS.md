# Kế hoạch kỹ thuật: Thêm nhiều actor nền từ log & Chuẩn hóa ràng buộc tạo biến thể

Tài liệu này gom phân tích khả thi, ước lượng tài nguyên, kế hoạch triển khai và bảng ngưỡng tham số đề xuất cho 2 task tiếp theo của ScenarioMiner (ADAS-24):

1. **Task 1:** Thêm nhiều actor phụ (tối đa ~5 actor có thật trong log) vào mô phỏng esmini & CARLA.
2. **Task 2:** Đơn giản hóa bảng tạo biến thể ở tab **Sự kiện** — bỏ việc kỹ sư tự nhập Min/Max rồi tự nhập lại "Giá trị tạo", thay bằng **chỉ nhập Giá trị tạo + bộ luật khoảng hợp lệ (rule-based bounds)** theo từng loại tình huống.

---

## Phần 1 — Thêm nhiều actor (~5) cho mô phỏng

### 1.1. Chốt phạm vi & cách hiểu
- Mỗi scene Argoverse 2 (`trk` đã chuẩn hóa trong `extract_logical`) vốn có nhiều đối tượng xung quanh (`vehicle`, `bus`, `pedestrian`, ...).
- Hiện tại `extract_logical` (`apps/api/scenariominer/pipeline_core/logical.py`) chỉ trích đúng **2 đối tượng**: `Ego` và `Actor` (đối tượng gây ra sự kiện `cut_in`, `hard_braking`, hoặc `pedestrian_crossing`).
- **Mục tiêu mới:** Trích thêm tối đa **`MAX_CONTEXT_ACTORS = 5`** đối tượng **có thật trong cùng cửa sổ thời gian `[f0, f1]`** của log (khác `Ego` và `Actor`).
  - Không ép đủ 5: nếu log chỉ có 0–4 đối tượng hợp lệ thì chỉ thêm đúng số đó, tuyệt đối không bịa thêm xe giả.
  - Nếu log có > 5 đối tượng hợp lệ thì xếp hạng theo độ gần và mức độ liên quan (nằm trong khung nhìn của Ego, không chồng hình) rồi lấy top 5.

### 1.2. Đánh giá độ khả thi
**Kết luận: Rất khả thi** với kiến trúc hiện tại, vì `compile_carla_xosc` (`apps/api/scenariominer/pipeline_core/carla_review.py`) đã viết sẵn vòng lặp tự động gắn `ScenarioMinerVehicleControl` + `speed_profile` cho mọi `ScenarioObject` dạng `Vehicle`.

Tuy nhiên, có **4 điểm kỹ thuật cần xử lý ngay từ thiết kế** để không làm hỏng esmini, CARLA, hay bộ kiểm chứng vật lý:

1. **Hình học đường thẳng (`straight_road.xodr`) và giới hạn đoạn Town05 road 34:**
   - `straight_road.xodr` hiện có 2 làn cùng chiều (`-1`, `-2`) và 2 làn ngược chiều (`1`, `2`), bề rộng `LANE_W = 3.5 m`.
   - `Town05_Opt` road 34 (`TOWN_ROAD = 34`, `TOWN_START = 123.278 m`) có chiều dài hữu hạn. Hiện tại `_place_in_town` chỉ ánh xạ làn `-1` và `-2` (sang làn `3`, `4` của Town05), và nếu bất kỳ `LanePosition` nào rơi ra ngoài đoạn đường này thì sẽ ném `CarlaReviewError` làm hỏng cả job.
   - **Giải pháp:**
     - Giai đoạn 1 chỉ lấy **xe cùng chiều** (`vehicle`, `bus`, lệch heading `<= 30°` so với Ego tại `f0`) nằm trong cửa sổ dọc an toàn quanh Ego (ví dụ `lon ∈ [-30 m, +80 m]`) và quy chiếu `lat` sang làn gần nhất trong `{-1, -2}` (có thể mở rộng thêm làn ngược chiều `1, 2` ở pha sau nếu kiểm chứng xong trên Town05).
     - Trong `_place_in_town`, nếu một actor nền (`Bg1..Bg5`) bị lọt ngoài giới hạn road 34 (ví dụ khi chạy biến thể có `ego_speed` cao hoặc `gap` lớn), **loại bỏ riêng actor nền đó** thay vì fail cả job CARLA.
2. **Chống chồng hình lúc khởi tạo (`INIT_OVERLAP`) và va chạm dây chuyền:**
   - Mỗi xe có kích thước chuẩn `VEH_LEN = 4.5 m`. Nếu đặt 2 xe trên cùng một làn cách nhau `< 8 m`, CARLA/ScenarioRunner sẽ spawn fail hoặc gây va chạm ngay giây đầu.
   - **Giải pháp:** Khi chọn top 5 actor nền, kiểm tra khoảng cách dọc trên từng làn (`|s_i - s_j| >= 8.0 m`) so với `Ego`, `Actor`, và các `Bg*` đã chọn. Nếu trùng thì bỏ qua ứng viên đó để lấy ứng viên kế tiếp.
3. **Cách điều khiển actor nền (giữ nhẹ & tái hiện được):**
   - Mỗi actor nền `Bg1..Bg5` dùng `LanePosition` + `AbsoluteSpeedAction` theo `speed_profile` (lấy mẫu 1 Hz từ log giống `Ego`), chạy thẳng giữ làn.
   - Không bật Traffic Manager autopilot cho actor nền từ log (để giữ tính quyết định/lặp lại được và tránh xe nền tự đánh lái cắt mặt phá hỏng kịch bản chính).
4. **Phân tách rõ vai trò với `Ego` & `Actor` chính:**
   - **Màu xe trong CARLA:** `Ego` giữ màu xanh dương (`20,90,220`), `Actor` chính giữ màu đỏ (`225,45,20`), còn `Bg1..Bg5` dùng bảng màu trung tính (xám, bạc, trắng, xanh đậm, than chì) để người duyệt nhận ra ngay nhân vật chính.
   - **Chỉ số & kiểm chứng (`simulate.py`, `physics_check.py`, `review_physics.py`):** Giữ nguyên việc tính `RMSE`, `TTC`, `tracking_status` trên cặp chính `(Ego, Actor)` để không làm nhiễu báo cáo. Riêng `sim_to_trajectory` và 2D replay (`SimReplay.tsx`) xuất thêm `Bg1..Bg5` để hiển thị trực quan.
   - **Dọn dẹp trên CARLA:** `_capture` trong `carla_review.py` phải ghi nhận cả `Bg*` vào tập `owned` để `DestroyActor` sạch sau mỗi job, tránh rò rỉ actor trên server CARLA.

### 1.3. Ước lượng độ ngốn tài nguyên (GPU, CPU, RAM, Thời gian)

| Thành phần | Hiện tại (2 actor) | Khi thêm tối đa 5 actor nền (tổng ≤ 7 actor) | Đánh giá |
|---|---|---|---|
| **esmini (headless CPU)** | ~0.2 – 0.8 s / kịch bản | ~0.3 – 1.0 s / kịch bản (+10–15% CPU/RAM) | Rất nhẹ, gần như không đổi |
| **`trajectory.json`** | 2 entity (~10–25 KB) | ≤ 7 entity (~35–80 KB) | Không đáng kể |
| **CARLA GPU / VRAM** | 1 bản đồ `Town05_Opt` + 3 camera `960×540` @ 25 FPS | Thêm tối đa 5 mesh `vehicle.audi.a2` (+5–12% GPU, +50–150 MB VRAM) | **Không nghẽn GPU** (điểm nghẽn chính vẫn là render 3 camera + encode video) |
| **CARLA CPU / Thời gian 1 job** | ~15 – 35 s / ca (2 Python vehicle controllers) | ~18 – 40 s / ca (**tăng khoảng +2–5 giây / job**, tức +10–15%) | Chấp nhận được hoàn toàn |
| **Mở rộng nếu thêm người đi bộ AI / >20 xe** | — | Tăng tải CPU rõ rệt + dễ nghẽn sync tick | Nên giữ trần `<= 5` xe nền chạy `speed_profile` ở đợt này |

### 1.4. Kế hoạch triển khai (Plan code)

Thực hiện theo đúng thứ tự invariant trong `AGENTS.md`: **Tài liệu → Schema/Logic → Generator/Sim → CARLA → UI → Test**.

1. **Bước 1 — Cập nhật tài liệu hợp đồng:**
   - `docs/rules.md`: bổ sung quy tắc trích tối đa 5 background actor từ log, không bịa thêm khi log ít hơn, không tính vào RMSE/TTC chính, và tự loại actor nền ngoài biên Town05 thay vì fail job.
   - `docs/data_model.md`: mô tả trường `background_actors` trong bản ghi `logical` và format `entities.Bg1..Bg5` trong `trajectory.json`.
   - `AGENTS.md`: ghi 1 dòng invariant mới.
2. **Bước 2 — Trích xuất actor nền (`apps/api/scenariominer/pipeline_core/logical.py`):**
   - Viết hàm `extract_background_actors(trk, f0, f1, origin, h0, exclude_ids, ego_lane, actor_lane, actor_gap0, max_count=5)`:
     - Lọc `object_type in ("vehicle", "bus")`, `category != 0`, tồn tại tại `f0`, lệch heading `<= 30°`, `lon ∈ [-30, 80] m`, `|lat| <= 5.5 m`.
     - Quy chiếu sang làn `-1` hoặc `-2`, lọc chống chồng hình `>= 8.0 m` cùng làn với `Ego`, `Actor` và các `Bg` đã chọn.
     - Sắp xếp ưu tiên theo khoảng cách tới Ego (`hypot(lon, lat)`), lấy tối đa 5, trích `s_offset`, `lane`, `v0`, `speed_profile` (1 Hz), `track_id`.
   - Lưu danh sách này vào `p["background_actors"]` (mặc định `[]` nếu không có).
3. **Bước 3 — Sinh OpenSCENARIO & chạy esmini (`xosc_gen.py`, `simulate.py`):**
   - `xosc_gen.py`: lặp qua `q.get("background_actors", [])`, thêm `ScenarioObject("Bg1", _car("bg1"))`, `TeleportAction(LanePosition(s0 + bg["s_offset"], 0, bg["lane"], 0))`, `AbsoluteSpeedAction` theo `bg["speed_profile"]`.
   - `simulate.py`: trong `sim_to_trajectory`, ngoài `"Ego"` và `"Actor"`, xuất thêm mọi entity `name.startswith("Bg")` có trong CSV của esmini. Giữ nguyên `min_ttc` và `fidelity` chỉ xét `Ego` & `Actor`.
4. **Bước 4 — Biên dịch & dọn dẹp trên CARLA (`carla_review.py`):**
   - Gán bảng màu trung tính cho `Bg*` (khác xanh `Ego` và đỏ `Actor`).
   - Trong `_place_in_town`: tách xử lý `LanePosition` cho `Bg*` — nếu waypoint trên `Town05` road 34 trả `None`, xóa toàn bộ `ScenarioObject`, `Private`, `ManeuverGroup` của `Bg*` đó khỏi cây XML thay vì raise lỗi.
   - Trong `_capture`: thêm mọi actor có `role_name` bắt đầu bằng `"Bg"` vào `owned` để destroy sạch trong khối `finally`.
5. **Bước 5 — Hiển thị trên 2D Replay (`apps/web/app/SimReplay.tsx`):**
   - Vẽ các entity `Bg*` với màu xám trung tính/viền mờ hơn `Ego` (xanh) và `Actor` (đỏ), kèm chú giải "Xe nền từ log" khi có ít nhất 1 `Bg*`.
6. **Bước 6 — Kiểm thử (`apps/api/tests/`):**
   - Unit test cho `extract_background_actors` (log có 0, 2, 10 xe; test chống chồng hình `< 8 m`).
   - Unit test `build_xosc` & `compile_carla_xosc` (xác nhận XML hợp lệ OpenSCENARIO 1.0/1.1, màu sắc phân biệt, drop `Bg*` ngoài Town05 không làm fail job).
   - Chạy thử thật 1 Run trên `esmini` và 1 job trên `CARLA Town05` để đo thời gian thực tế.

---

## Phần 2 — Tab "Sự kiện": Đơn giản hóa Min/Max & Đề xuất Rule-based Bounds

### 2.1. Phân tích bất hợp lý hiện tại & So sánh 2 hướng
Hiện tại trên tab **Sự kiện** (`apps/web/app/WorkspaceScreens.tsx`), bảng tham số đang có 5 cột: `Tham số | Log | Min | Max | Giá trị tạo`.

- **Vấn đề:** Kỹ sư được tự sửa `Min`/`Max` → bấm *Lưu khoảng* → rồi lại tự nhập `Giá trị tạo` nằm trong chính `Min`/`Max` mình vừa đặt.
  - Về mặt logic, **tự đặt luật rồi tự kiểm tra chính mình là thừa**, không có ý nghĩa ràng buộc kỹ thuật.
  - Về mặt UX, người dùng phải làm 2 bước liên tiếp (*Lưu khoảng* rồi mới được *Tạo kịch bản mới*), bảng bị chật và nhiều ô input gây rối.
- **So sánh 2 hướng:**
  - **Hướng 1 (Chỉ nhập Giá trị tạo, không ràng buộc cứng):** Gọn nhất, nhưng dễ nhập nhầm giá trị phi lý (ví dụ `ego_speed = 100 m/s` hoặc `initial_gap = 200 m` làm văng khỏi đoạn road 34 của Town05, hoặc `lane_change_duration = 0.2 s` gây fail vật lý).
  - **Hướng 2 (Chỉ nhập Giá trị tạo + Rule-based Bounds định sẵn theo từng loại tình huống — KHUYÊN DÙNG):**
    - Bỏ 2 cột input `Min`/`Max` và nút *Lưu khoảng* thừa.
    - Mỗi tham số đầu vào chỉ còn **1 ô nhập "Giá trị tạo"** (mặc định điền sẵn giá trị đo từ log `observed`), kèm dòng gợi ý khoảng hợp lệ ngay dưới/cạnh ô nhập (ví dụ `1.5 – 6.0 s`).
    - Backend (`validators.py` + `variants.py`) và Frontend cùng dùng chung bộ luật khoảng hợp lệ (**single source of truth**, có thể xuất từ 1 file JSON/policy hoặc trả sẵn `range_min`/`range_max` với `range_source = "policy"` trong API để giữ tương thích schema hiện có và không vỡ tab Hàng duyệt).
    - Vừa giữ được kiểm soát vật lý/hình học thật sự, vừa giảm một nửa thao tác cho kỹ sư.

### 2.2. Đề xuất khoảng hợp lệ (Rule-based Bounds) cho từng loại tình huống

Các ngưỡng dưới đây được tính toán trực tiếp dựa trên:
- `physics_limits.json`: `accel_max = 5.0 m/s²`, `decel_max = 8.0 m/s²`, `friction_mu = 0.8` (`μ·g ≈ 7.85 m/s²`), `pedestrian.speed_max = 3.0 m/s`.
- `validators.py`: kiểm tra gia tốc ngang sinusoidal của cut-in (`d >= sqrt(LANE_W · π² / (2 · μ · g)) ≈ 1.484 s`), giảm tốc phanh (`<= 8.0 m/s²`), tốc độ người đi bộ (`<= 3.0 m/s`).
- `carla_review.py`: đoạn trình diễn `Town05_Opt` road 34 (`TOWN_START = 123.278 m`) và `MAX_CAPTURE_SECONDS = 36 s`.

#### A. Tình huống `cut_in` (Xe cắt làn)

| Tham số (`key`) | Nhãn UI | Đơn vị | Khoảng đề xuất `[min, max]` | Lý do chọn khoảng |
|---|---|---|---|---|
| `start_time` | Thời điểm bắt đầu đổi làn | `s` | **`0.5 – 10.0`** | `< 0.5 s` chưa kịp quan sát trạng thái trước khi cắt; `> 10 s` kéo dài video vô ích và dễ hết đoạn đường Town05. |
| `lane_change_duration` | Thời gian đổi làn | `s` | **`1.5 – 6.0`** | `validators.py` tính cận dưới vật lý cho làn `3.5 m` là **`1.484 s`** (`< 1.5 s` chắc chắn fail ma sát ngang); `> 6.0 s` quá chậm, không còn là cut-in. |
| `initial_gap` | Khoảng cách dọc ban đầu | `m` | **`5.0 – 50.0`** | `VEH_LEN = 4.5 m`, nên `< 5.0 m` dễ chồng hình/va chạm ngay lúc spawn; `> 50 m` vượt xa tầm tương tác và dễ tràn road 34 của Town05. *(Nếu sau này muốn hỗ trợ xe từ phía sau vượt lên cắt ngang, mở cận dưới sang `-15.0` kèm bỏ chặn `gap0 >= 0` ở `variants.py`.)* |
| `ego_speed` | Tốc độ ego | `m/s` | **`2.0 – 30.0`** | Tương đương ~7 – 108 km/h (bao phủ từ nội đô chậm đến cao tốc). `< 2 m/s` gần như đứng yên; `> 30 m/s` chạy hết road 34 chỉ trong ~4 giây. |
| `min_distance` | Khoảng cách nhỏ nhất | `m` | *(Chỉ đọc — tính sau chạy)* | Đầu ra đo từ mô phỏng, không phải đầu vào. |

**Ràng buộc chéo cho `cut_in`:**
- `start_time + lane_change_duration <= 15.0 s` (giữ thời lượng kịch bản gọn, không vượt trần capture 36 s).
- Ước lượng quãng đường chạy `ego_speed * (start_time + lane_change_duration + 2.0) <= 120 m` (cảnh báo nếu quá dài so với Town05 road 34).

---

#### B. Tình huống `hard_braking` (Phanh gấp)

| Tham số (`key`) | Nhãn UI | Đơn vị | Khoảng đề xuất `[min, max]` | Lý do chọn khoảng |
|---|---|---|---|---|
| `start_time` | Thời điểm bắt đầu phanh | `s` | **`0.5 – 10.0`** | Đủ thời gian ổn định xe trước khi đạp phanh (`pre` phase trong `xosc_gen.py`). |
| `speed_before` | Tốc độ trước phanh | `m/s` | **`3.0 – 35.0`** | ~11 – 126 km/h. Dưới `3 m/s` không đủ biên độ để tạo tình huống phanh gấp rõ rệt. |
| `speed_after` | Tốc độ sau phanh | `m/s` | **`0.0 – 30.0`** | Cho phép phanh dừng hẳn về `0 m/s`. |
| `brake_duration` | Thời gian phanh | `s` | **`0.5 – 8.0`** | `< 0.5 s` quá gắt (gây jerk/giảm tốc ảo); `> 8.0 s` là giảm tốc từ từ, không còn là phanh gấp. |
| `deceleration` | Gia tốc chậm dần trung bình | `m/s²` | *(Chỉ đọc — tự tính)* | Tính từ `(speed_before - speed_after) / brake_duration`. |

**Ràng buộc chéo cho `hard_braking`:**
- `speed_after < speed_before` (phải có giảm tốc thực sự; nếu `speed_before - speed_after < 1.0 m/s` báo lỗi).
- `decel = (speed_before - speed_after) / brake_duration <= 8.0 m/s²` (khớp cứng `PHYSICS_LIMITS["vehicle"]["decel_max"]`).
- Khuyến nghị (cảnh báo mềm hoặc chặn nhẹ): `decel >= 2.0 m/s²` để đúng bản chất *phanh gấp* (thay vì thả trôi).

---

#### C. Tình huống `pedestrian_crossing` (Người đi bộ băng ngang)

| Tham số (`key`) | Nhãn UI | Đơn vị | Khoảng đề xuất `[min, max]` | Lý do chọn khoảng |
|---|---|---|---|---|
| `start_time` | Thời điểm bắt đầu băng qua | `s` | **`0.5 – 10.0`** | Đồng bộ cửa sổ quan sát trước/sau hành động. |
| `ego_speed` | Tốc độ ego | `m/s` | **`2.0 – 25.0`** | ~7 – 90 km/h (bối cảnh đô thị / đường nhánh có người đi bộ). |
| `pedestrian_speed` | Tốc độ người đi bộ | `m/s` | **`0.4 – 3.0`** | `< 0.4 m/s` gần như đứng im; trần cứng **`3.0 m/s`** theo `physics_limits.json` (`PED_MAX_SPEED`). |
| `initial_distance` | Khoảng cách dọc ban đầu | `m` | **`5.0 – 60.0`** | `< 5 m` quá sát mũi xe lúc khởi tạo; `> 60 m` khó quan sát người đi bộ rõ trên camera và dễ vượt đoạn đường trình diễn. |
| `crossing_duration` | Thời gian băng qua | `s` | **`1.0 – 12.0`** | Đủ để đi hết ít nhất 1–2 làn đường (`3.5 – 7 m`) ở tốc độ đi bộ bình thường (`0.8 – 1.8 m/s`). |
| `min_distance`, `time_to_closest` | Khoảng cách nhỏ nhất / Thời điểm gần nhất | `m` / `s` | *(Chỉ đọc — tính sau chạy)* | Đầu ra đo sau mô phỏng. |

**Ràng buộc chéo cho `pedestrian_crossing`:**
- Quãng đường đi bộ `pedestrian_speed * crossing_duration >= 2.0 m` (đảm bảo người đi bộ thực sự di chuyển băng qua đường).
- `start_time + crossing_duration <= 18.0 s`.

---

#### D. Ghi chú cho `wrong_way` (nếu mở rộng generator sau này)
Hiện `wrong_way` mới có trong schema, chưa có generator/variant. Khi mở rộng có thể áp bộ ngưỡng tương tự: `start_time: 0.5–10.0 s`, `ego_speed: 2.0–30.0 m/s`, `actor_speed: 2.0–25.0 m/s`, `initial_distance: 15.0–80.0 m`.

### 2.3. Kế hoạch triển khai cho Task 2
1. **Cập nhật tài liệu trước (`AGENTS.md`, `docs/rules.md`, `docs/api.md`):**
   - Ghi rõ bỏ cơ chế kỹ sư tự chỉnh `Min/Max` trên UI Sự kiện; thay bằng bộ giới hạn quy tắc cố định (`policy_bounds`) theo loại tình huống.
2. **Backend (`apps/api/scenariominer/pipeline_core/variant_bounds.json`, `variants.py`, `validators.py`, `parameters.py`, `main.py`):**
   - Tách toàn bộ bảng ngưỡng ra file JSON có version **`apps/api/scenariominer/pipeline_core/variant_bounds.json`** (cùng mẫu với `physics_limits.json`, có `version` và `_sources`), load làm nguồn chuẩn duy nhất (single source of truth).
   - Khi build `parameters` trả ra API, gắn `range_min` / `range_max` từ `variant_bounds.json` (với `range_source = "policy"`) cho các tham số đầu vào; endpoint `POST /scenarios/{id}/variants` kiểm tra trực tiếp theo file policy này + `validate_concrete`.
   - Frontend đọc luôn `range_min` / `range_max` từ API payload để hiển thị gợi ý và kiểm tra form, không phải hardcode trùng ở UI.
   - Đánh giá có giữ `PATCH /scenarios/{id}` ở trạng thái tương thích ngược hay bỏ hẳn tùy yêu cầu bài test hiện tại.
3. **Frontend (`apps/web/app/WorkspaceScreens.tsx`, `apps/web/app/page.tsx`):**
   - Bỏ 2 cột input `Min`, `Max` và nút *Lưu khoảng*, bỏ trạng thái `isDirty` thừa.
   - Bảng tham số gọn lại còn **3 cột**: `Tham số | Giá trị log | Giá trị tạo (kèm gợi ý khoảng hợp lệ)`.
   - Kiểm tra biên + ràng buộc chéo ngay trên form (báo lỗi inline rõ ràng nếu vượt khoảng hoặc vi phạm `decel <= 8 m/s²`, `speed_after < speed_before`) trước khi gửi `POST /scenarios/{id}/variants`.
4. **Kiểm thử (`apps/api/tests/test_variants.py`, `test_review_fixes.py`):**
   - Cập nhật test biến thể cho bộ `VARIANT_BOUNDS` mới (case hợp lệ ở 2 đầu mút, case vượt biên, case vi phạm ràng buộc chéo).
