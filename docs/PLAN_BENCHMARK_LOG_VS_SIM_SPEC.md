# Đặc tả & Kế hoạch thực thi Benchmark: Log thực – esmini – CARLA

> **Tài liệu chuẩn duy nhất** (hợp nhất từ các bản thảo trước và toàn bộ phản biện kỹ thuật). Dùng làm checklist để thành viên nhóm và coding agent thực thi tuần tự từ đo baseline, nâng cấp code đến hiệu chỉnh ngưỡng và xuất báo cáo.

---

## 1. Mục tiêu & Kiến trúc Benchmark 3 tầng

Đánh giá độ khớp vật lý và hành vi của ScenarioMiner trên cùng một tập kịch bản cố định qua 3 tầng nối tiếp nhau để tách bạch lỗi của **log/generator** với lỗi của **controller/mô phỏng CARLA**:

1. **Chặng 1 (`Log thực` $\leftrightarrow$ `esmini`):** Đo độ khớp vị trí, tốc độ và mức độ nguy hiểm của generator. Vì `esmini` chạy thuần theo động học/tọa độ, nó vẫn chạy mượt kể cả khi đầu vào vi phạm vật lý.
2. **Lớp kiểm tra vật lý (`R14a`):** Chạy 10 luật vật lý trong `physics_check.py` trên quỹ đạo `esmini` (và chạy lại trên `CARLA`) để phân biệt kịch bản khả thi với kịch bản bất khả thi về vật lý.
3. **Chặng 2 (`esmini` $\leftrightarrow$ `CARLA` — V3):** Đo độ bám tốc độ (`speed_series`) và độ khớp an toàn tương đối (`min_distance`, `min_TTC`, `conflict_match`) trên `Town05_Opt`. **Không so tọa độ tuyệt đối** do khác hình học bản đồ.

### Quy tắc bất biến phải tuân theo (`AGENTS.md` / `CLAUDE.md`)
- Mọi thay đổi hành vi hoặc nâng phiên bản `physics_limits.json` phải sửa theo thứ tự: **`docs/rules.md` → `docs/data_model.md` → `physics_limits.json` → code → tests**.
- **Chưa có nhãn tay thì không báo Precision/Recall** (R23a).
- Luôn báo cáo kèm **tỉ lệ ca bị loại ở Town05 preflight (R50)** để tránh thiên lệch chọn mẫu (survivorship bias).

---

## 2. Hiện trạng codebase & Các điểm cần bổ sung

### Đã có sẵn
- `apps/api/scenariominer/pipeline_core/simulate.py`: `fidelity()` (tính `ADE`, `FDE`, `ADE_lon`, `ADE_lat`, `RMSE_lon`, `RMSE_lat`, `min_dist` trên `sim`), `min_ttc()`, `ttc_level()`.
- `apps/api/scenariominer/pipeline_core/physics_check.py` & `physics_limits.json` (`1.1.0-trial`): 10 luật vật lý R14a (Savitzky-Golay), `tracking_errors()` so tốc độ CARLA vs esmini (`1.5 m/s` liên tục `0.5 s`, `max_gap = 0.15 s`).
- `apps/api/scenariominer/pipeline_core/review_physics.py`: ghi telemetry + đánh giá `physics_result` cho từng job CARLA.
- `scripts/carla_physics/esmini_batch_check.py`: chạy lại R14a trên toàn bộ `trajectory.json` đã lưu.

### Các thiếu sót cần xử lý trong kế hoạch này
1. **`min_dist` và `min_ttc` chưa có bản tính trên log:** hiện mới tính trên `sim`, chưa đo được độ lệch so với log thực. Lưu ý: `min_dist` hiện tại là **khoảng cách giữa hai tâm**, không phải khoảng hở hộp bao — phải ghi rõ định nghĩa khi báo cáo.
2. **`TTC = inf` chưa có quy tắc xử lý:** khi hai xe không tiếp cận nhau, `min_ttc` trả `inf` nên `|TTC_sim - TTC_log|` không xác định.
3. **Ngưỡng V3 đang dùng chung `1.5 m/s` cho cả ô tô và người đi bộ:** người đi bộ đi `1.2 m/s` đứng yên hoàn toàn vẫn có thể lọt ngưỡng `1.5 m/s`.
4. **Ngưỡng Tầng B (`Log ↔ esmini`) chưa có căn cứ thực nghiệm:** phải lấy từ phân vị (`P50 / P75 / P90`) trên tập baseline thay vì đặt số cảm tính.
5. **Chưa tách lỗi đầu vào (`R14a fail`) với lỗi bám CARLA (`R14a pass, V3 fail`)** và chưa có script chạy benchmark offline đọc trực tiếp `logical.json`, `trajectory.json`, `control_log.csv`.

---

## 3. Quy chuẩn chỉ số & Ngưỡng (3 tầng)

### Tầng A — Ngưỡng vật lý & an toàn cứng (Giữ nguyên từ `physics_limits.json`)
- **Ô tô:** `accel_max = 5.0 m/s²`, `decel_max = 8.0 m/s²` (Punzo et al.), `friction_mu = 0.8` ($\mu \cdot g \approx 7.85\text{ m/s}^2$), `jerk_max = 20.0 m/s³` (Savitzky-Golay).
- **Người đi bộ:** `speed_max = 3.0 m/s`, `accel_max = 3.0 m/s²`.
- **Mức xung đột TTC:** `TTC ≤ 1.5 s` là `nghiem_trong` (theo FHWA SSAM); `1.5 < TTC ≤ 3.0 s` là `nhe` (quy ước nội bộ của dự án, không ghi là mốc gốc SSAM).

### Tầng B — Độ khớp `Log thực` $\leftrightarrow$ `esmini`
- **Tách 2 nhóm bối cảnh:**
  - *Nhóm 1 (đánh giá chính):* `curved = False` và `ego_synthetic = False`.
  - *Nhóm 2 (báo cáo riêng):* `curved = True` hoặc `ego_synthetic = True` (không ép `ADE` vị trí vì đường mẫu là đường thẳng; không đánh giá `Speed_RMSE` của Ego khi `ego_synthetic = True`).
- **Quy chuẩn các chỉ số:**
  - **Vị trí (`ADE`, `RMSE_lon`, `RMSE_lat`):** chốt mốc phân hạng Tốt / Chấp nhận / Kém từ **phân vị thực nghiệm trên tập baseline ở Giai đoạn 1** (ghi rõ là ngưỡng thực nghiệm, không bịa công thức gần đúng).
  - **Tốc độ (`Speed_RMSE`, `Speed_Max_Abs`, `decel_error`):** kiểm tra phân bố trên baseline ở Giai đoạn 1 để xác nhận mức độ phân biệt trước khi đưa vào bảng xếp hạng.
  - **Khoảng cách tối thiểu (`min_dist`, tâm–tâm):** dùng **ngưỡng hỗn hợp** (đạt khi sai số tuyệt đối $\le \delta_{\text{abs}}$ **hoặc** sai số tương đối $\le \delta_{\text{rel}}\%$) để không bất công khi khoảng cách thật nhỏ ($\approx 1\text{ m}$).
  - **Mức xung đột & TTC (`conflict_match`, `min_ttc_error`):**
    - Sắp thứ tự mức xung đột: `khong (0) < nhe (1) < nghiem_trong (2) < va_cham (3)`.
    - `conflict_match`: khớp chính xác (`|Δlevel| = 0`) là Tốt, lệch 1 bậc (`|Δlevel| = 1`) là Chấp nhận, lệch $\ge 2$ bậc là Kém.
    - Chỉ tính hiệu số `|TTC_sim - TTC_log|` trên các ca mà **cả hai bên đều hữu hạn** (`isfinite`).

### Tầng C — Độ bám `esmini` $\leftrightarrow$ `CARLA` (V3)
- **Tách ngưỡng tốc độ theo loại tác nhân trong `physics_limits.json`:**
  - **Ô tô (`vehicle`):** mốc khởi điểm `1.5 m/s` liên tục `≥ 0.5 s` (khi hiệu chỉnh sẽ kiểm tra thêm khả năng nới nhẹ pha chuyển tiếp đầu của `hard_braking` nếu controller trễ hợp lý vài trăm ms).
  - **Người đi bộ (`pedestrian`, `role == "Actor"`):** thêm `carla_tracking_ped_speed_error`, mốc khởi điểm **`0.5 m/s`** liên tục `≥ 0.5 s`.
- **Bổ sung chỉ số an toàn tương đối trên CARLA (độc lập hệ tọa độ):** `min_dist_error_carla`, `min_ttc_error_carla` (chỉ khi hữu hạn), `conflict_match_carla`.
- **Ma trận phân rã `R14a (esmini)` $\times$ `V3 (CARLA)`:**

| `R14a` (esmini) | `V3` (CARLA) | Phân loại | Ghi chú phân tích |
|---|---|---|---|
| **Pass** | **Pass** | Đạt toàn diện | Mô phỏng bám tốt, hợp lý vật lý. |
| **Pass** | **Fail** | Lệch CARLA cần điều tra | Có thể do **controller**, **lệch spawn**, hoặc **hình học Town05** (ghi rõ cột *nghi ngờ nguyên nhân* khi rà nhãn, không mặc định 100% do controller). |
| **Fail** | **Fail** | Từ chối vật lý hợp lý | Đầu vào đã vi phạm vật lý; tách khỏi lỗi bám CARLA. |
| **Fail** | **Pass** | Cảnh báo R14a nhẹ | Rà soát xem ngưỡng R14a có quá chặt không. |

---

## 4. Kế hoạch thực thi 5 giai đoạn (Agent Checklist)

### Giai đoạn 1 — Đo phân vị baseline để chốt ngưỡng Tầng B *(Không cần CARLA)*
- **Việc cần làm:** Chạy script đo trên tập scenario baseline sẵn có (tách Nhóm 1 `curved=False, ego_synthetic=False` và Nhóm 2) để xuất các phân vị `P25 / P50 / P75 / P90` của `ADE`, `RMSE_lat`, `Speed_RMSE`, `min_dist_error`, `conflict_match`.
- **Đầu ra:** Số liệu phân vị thực nghiệm dùng để điền ngưỡng Tầng B cố định (và quyết định có giữ `Speed_RMSE` của chặng 1 làm tiêu chí chấm hay chỉ báo cáo tham khảo).

### Giai đoạn 2 — Cập nhật tài liệu & Code nâng cấp bộ đo *(Theo thứ tự docs → JSON → code → test)*
- **File cần sửa / tạo:**
  1. `docs/rules.md`: ghi rõ tách ngưỡng `carla_tracking_ped_speed_error` cho người đi bộ và định nghĩa `min_dist` / `conflict_match`.
  2. `apps/api/scenariominer/pipeline_core/physics_limits.json`: thêm `"carla_tracking_ped_speed_error": 0.5` (giữ trạng thái `-trial` cho đến khi xong Giai đoạn 4).
  3. `apps/api/scenariominer/pipeline_core/physics_check.py`: trong `tracking_errors()`, chọn ngưỡng `carla_tracking_ped_speed_error` khi `carla.get("actor_kind") == "pedestrian"` và `role == "Actor"`.
  4. `apps/api/scenariominer/pipeline_core/simulate.py` (hoặc helper riêng): bổ sung hàm tính `min_dist`, `min_ttc`, `ttc_level` trên quỹ đạo log (`log_t`, `log_rel`, tốc độ log) và `conflict_match` xử lý `inf`.
  5. `scripts/carla_physics/run_fidelity_benchmark.py`: đọc `report/benchmark_manifest.json` + artifact đã lưu (`logical.json`, `trajectory.json`, `control_log.csv` / `physics.json`), tính offline đủ 4 nhóm chỉ số + ma trận `R14a × V3` + hỗ trợ `--sweep-thresholds` và xuất `report/benchmark_fidelity.jsonl` & `report/benchmark_fidelity.md`.
  6. `apps/api/tests/`: thêm unit test cho ngưỡng người đi bộ ở `tracking_errors()`, `conflict_match` với `inf`, và hàm tính `min_dist`/`min_ttc` trên log.
- **Tiêu chí xong:** `ruff check` và `pytest apps/api/tests` pass 100%.

### Giai đoạn 3 — Chốt tập Benchmark cố định (`report/benchmark_manifest.json`)
- **Việc cần làm:**
  - Chọn phân tầng ~30–45 ca từ `AV2 val` (10–15 ca mỗi loại `cut_in`, `hard_braking`, `pedestrian_crossing`, gồm đường thẳng, vài ca cong đối chứng, và phanh rất gấp).
  - Ghi rõ trong `report/benchmark_manifest.json`:
    - Metadata cố định: `git_commit`, `esmini_version`, `carla_version`, `physics_limits_version`, `seed`.
    - Thống kê chọn mẫu: **tổng số ứng viên trước Town05 preflight, số bị loại theo mã lỗi, và tỉ lệ giữ lại**.
    - Danh sách scenario + phân chia cố định `split: "calibration"` (~60–70%) và `split: "holdout"` (~30–40%).
  - Chạy lặp **2–3 lần** trên một tập con nhỏ (ví dụ 5–6 ca) ở CARLA để đo phương sai độ lặp lại.

### Giai đoạn 4 — Gắn nhãn mù & Hiệu chỉnh ngưỡng V3
- **Quy trình chống thiên lệch:**
  - Gắn nhãn **mù (blind)**: reviewer **chỉ xem video CARLA** (không mở đồ thị `speed_series` lúc gắn nhãn) để gán `ok` / `mismatch` và cột `suspected_cause` (`controller` / `spawn` / `town05_geometry` / `input_physics`), lưu vào `report/labels/carla_tracking_benchmark_labels.csv`.
  - Nếu có 2 người gắn độc lập: tính thêm **Cohen's kappa** để đo độ đồng thuận.
- **Quét ngưỡng & chốt policy:**
  - Chạy `run_fidelity_benchmark.py --sweep-thresholds` **chỉ trên tập `calibration`** (cả tập tổng và tập lọc `R14a pass`):
    - Ô tô: `(1.0, 1.5, 2.0 m/s) × (0.3, 0.5 s)`.
    - Người đi bộ: `(0.3, 0.5 m/s) × (0.3, 0.5 s)`.
  - Đánh giá cặp ngưỡng đã chọn trên tập **`holdout`**, báo kèm khoảng tin cậy (bootstrap) và ghi rõ là số liệu chỉ thị nếu cỡ mẫu từng nhóm nhỏ.
  - Cập nhật `docs/rules.md` rồi nâng `physics_limits.json` từ `1.1.0-trial` lên `1.2.0` (ghi rõ tập hiệu chỉnh vào `_sources`).

### Giai đoạn 5 — Xuất báo cáo cuối & Biểu đồ
- Sinh `report/benchmark_fidelity.md` gồm:
  1. Thống kê Town05 preflight (tỉ lệ giữ/loại) + độ lặp CARLA (phương sai 2–3 lần chạy).
  2. Bảng tổng quan 3 tầng (`Log → esmini → CARLA`) tách Nhóm 1 (đường thẳng, ego thật) và Nhóm 2.
  3. Bảng kiểm tra vật lý `R14a` (tỉ lệ `passed` / `warning` + top mã lỗi).
  4. Ma trận phân rã `R14a × V3` kèm `min_dist_error_carla`, `conflict_match_carla` và `suspected_cause`.
  5. Bảng Sensitivity Analysis trên `calibration` và kết quả kiểm chứng trên `holdout`.
  6. 2 biểu đồ chính: Boxplot `ADE` & `Speed_RMSE` theo 3 loại tình huống, và đồ thị tốc độ 3 đường (**Log thực vs esmini vs CARLA**) cho 1 ca bám tốt + 1 ca lệch rõ.

---

## Phụ lục — Vì sao Log gốc vẫn khác `esmini` (lý do bắt buộc đo Tầng B)

Dù `esmini` không có vật lý động cơ/phanh, quỹ đạo chạy trên `esmini` vẫn khác log Argoverse 2 gốc vì quá trình chuyển đổi **nén dữ liệu thô thành kịch bản tham số hóa**:

- **Ép hình học đường (hiện trạng đường thẳng):** Bản đồ Argoverse 2 là đường cong/giao lộ thực tế, nhưng bản xuất hiện tại ép về một con đường thẳng (`straight_road.xodr`), gây lệch tọa độ ngang và vị trí trên các ca đường cong.
- **Đơn giản hóa quỹ đạo thành vài tham số:** Thay vì phát lại từng điểm tọa độ 0.1 s của log, `.xosc` chỉ giữ vài tham số tóm tắt (tốc độ đầu, gia tốc phanh tuyến tính 1 bậc, thời gian đổi làn, bước chuyển làn mượt chuẩn) → làm mất các đoạn tăng/giảm tốc nhiều nhịp (thấy rõ nhất ở `hard_braking`).
- **Ego minh họa (`ego_synthetic=True`):** Khi log không có xe nền/AV phù hợp đi cạnh tình huống, hệ thống tổng hợp một xe Ego chạy đều tốc độ giả định, khiến khoảng cách tương đối và mức xung đột có thể khác log gốc.
- **Làm mượt & cắt mép dữ liệu:** Bộ sinh kịch bản chuẩn hóa mốc bắt đầu/kết thúc, nội suy/làm mượt nhiễu cảm biến từ log gốc và giới hạn phạm vi tham số theo V1/V2.
- **Cần đo để tách nguồn sai số:** Phải đo Tầng B (`Log ↔ esmini`) trước thì khi sang Tầng C (`esmini ↔ CARLA`) mới phân biệt được độ lệch là do **bản thân file `.xosc` đã nén sai từ log** hay do **vật lý/bộ điều khiển của CARLA không bám nổi `.xosc`**.
