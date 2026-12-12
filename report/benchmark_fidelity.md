# Báo cáo Benchmark Tổng hợp ScenarioMiner (Phát hiện sự kiện & Độ khớp mô phỏng 3 tầng)

> **Trạng thái hiện tại:** Đã hoàn thành đầy đủ cả **khâu Phát hiện sự kiện (Tầng A: So sánh `Rule-based 4.4.0` vs `Luật nới lỏng + ML XGBoost` trên 790 ca test từ 20.000 log AV2 — F1 tăng `0,652` → `0,871`)** lẫn **khâu Độ khớp mô phỏng (Tầng B `Log ↔ esmini` bằng detector mặc định `rule_ml` `4.4.0+ml.20261211`, `n = 78` và Tầng C `esmini ↔ CARLA OpenDRIVE`, `n = 30`, policy chính thức `1.2.0`)** cho hệ **5 loại tình huống**. Hệ thống đã bỏ `CARLA (Town05)` khỏi Hàng duyệt và chuyển hoàn toàn sang **`CARLA (OpenDRIVE)`** với tỷ lệ chạy thành công **`30/30` (`100.0%`)**.

---

## 1. Tầng A — Benchmark Bộ phát hiện: `Rule-based (4.4.0)` vs `Luật nới lỏng + ML (XGBoost)`

Nguồn dữ liệu chi tiết và tái lập: [docs/BENCHMARK_DETECTOR.md](../docs/BENCHMARK_DETECTOR.md) và [ml_labeling/train/train.ipynb](../ml_labeling/train/train.ipynb).

### 1.1. Thiết lập thực nghiệm

| Cách | Ai tìm ứng viên nghi ngờ | Ai quyết định giữ/loại |
|---|---|---|
| **Cách 1 — Rule-based (`4.4.0`)** | Bộ luật `av2-rule-detector 4.4.0` | Bộ luật `4.4.0` |
| **Cách 3 — Luật nới lỏng + ML *(được chọn mặc định)*** | Cùng bộ luật nhưng nới lỏng ngưỡng | Model **XGBoost** (1 model chung cho cả 5 loại, **177 đặc trưng**, trung bình 3 lần train) |

- **Tập dữ liệu & chia tập:** Quét **20.000 log** Argoverse 2 Motion Forecasting (`val`) tìm được **4.203 ca nghi ngờ**; người duyệt toàn bộ (**2.080 đúng, 2.007 sai, 116 không rõ** bị bỏ qua khi train/test). Chia **80/20 theo log** (không log nào nằm ở cả hai tập): **3.297 ca train**, **790 ca test** (`398` đúng, `392` sai). Ngưỡng giữ ca của ML được chọn bằng cross-validation trên tập train, hoàn toàn không dùng tập test.

### 1.2. Bảng so sánh chi tiết `Rule-based (4.4.0)` vs `Luật nới lỏng + ML` trên tập test (`n = 790`)

| Loại tình huống | Cách | Precision | Recall | **F1** | TP | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| `cut_in` | Rule `4.4.0` | `0.735` | `0.587` | `0.652` | 61 | 22 | 43 |
| | **ML (XGBoost)** | **`0.757`** | **`0.779`** | **`0.768`** | 81 | 26 | 23 |
| `hard_braking` | Rule `4.4.0` | **`0.931`** | `0.458` | `0.614` | 27 | 2 | 32 |
| | **ML (XGBoost)** | `0.839` | **`0.797`** | **`0.817`** | 47 | 9 | 12 |
| `pedestrian_crossing` | Rule `4.4.0` | **`0.952`** | `0.561` | `0.706` | 119 | 6 | 93 |
| | **ML (XGBoost)** | `0.942` | **`1.000`** | **`0.970`** | 212 | 13 | 0 |
| `oncoming_intrusion` *(1)* | Rule `4.4.0` | `0.333` | `0.125` | `0.182` | 1 | 2 | 7 |
| | **ML (XGBoost)** | **`0.500`** | **`0.375`** | **`0.429`** | 3 | 3 | 5 |
| `cut_out` *(1)* | Rule `4.4.0` | `0.333` | `0.133` | `0.190` | 2 | 4 | 13 |
| | **ML (XGBoost)** | **`0.524`** | **`0.733`** | **`0.611`** | 11 | 10 | 4 |
| **Gộp cả 5 loại (Micro)** | Rule `4.4.0` | **`0.854`** | `0.528` | `0.652` | 210 | 36 | 188 |
| | **ML (XGBoost)** | `0.853` | **`0.889`** | **`0.871`** | 354 | 61 | 44 |
| **Trung bình 5 loại (Macro)** | Rule `4.4.0` | `0.657` | `0.373` | `0.469` | — | — | — |
| | **ML (XGBoost)** | **`0.712`** | **`0.737`** | **`0.719`** | — | — | — |

*(1) Tập test chỉ có `8` ca `oncoming_intrusion` và `15` ca `cut_out` đúng — số mẫu còn ít nên khoảng tin cậy rộng.*

### 1.3. Khoảng tin cậy 95% (Wilson) và nhận xét Tầng A

| Loại tình huống | Precision — Rule `4.4.0` | Precision — **ML** | Recall — Rule `4.4.0` | Recall — **ML** |
|---|---|---|---|---|
| `cut_in` | `0.63–0.82` | `0.67–0.83` | `0.49–0.68` | **`0.69–0.85`** |
| `hard_braking` | `0.78–0.98` | `0.72–0.91` | `0.34–0.58` | **`0.68–0.88`** |
| `pedestrian_crossing` | `0.90–0.98` | `0.90–0.97` | `0.49–0.63` | **`0.98–1.00`** |
| `oncoming_intrusion` | `0.06–0.79` | `0.19–0.81` | `0.02–0.47` | `0.14–0.69` |
| `cut_out` | `0.10–0.70` | `0.32–0.72` | `0.04–0.38` | **`0.48–0.89`** |
| **Cả 5 loại (gộp)** | `0.80–0.89` | `0.82–0.88` | `0.48–0.58` | **`0.85–0.92`** |

- **Nhận xét chính:**
  1. **Tăng vượt trội khả năng bắt đúng tình huống mà không đánh đổi độ chính xác:** So với `Rule 4.4.0`, **Luật nới lỏng + ML** nâng Micro Recall từ **`0.528` → `0.889`** (+36,1 điểm %, giảm ca bỏ sót FN từ `188` xuống `44`) trong khi giữ nguyên Precision ở **`0.853`**, đẩy **Micro F1 từ `0.652` lên `0.871`** và **Macro F1 từ `0.469` lên `0.719`**. Chạy nguyên phần phát hiện của pipeline trên `544` log test cho kết quả gần như trùng khớp (`F1`: `0.650` → `0.874`).
  2. **Tách biệt có ý nghĩa thống kê ở 3 loại chính:** Với `cut_in`, `hard_braking` và `pedestrian_crossing`, khoảng tin cậy 95% Wilson của Recall giữa 2 phương pháp **tách hẳn nhau**, khẳng định bộ dò ML bắt được nhiều tình huống thật hơn rõ rệt.
  3. **Giới hạn cần nêu minh bạch:** *(a)* Recall là **recall tương đối** trên tập ứng viên mà luật nới lỏng tạo ra (những tình huống mà ngay cả luật nới lỏng cũng bỏ sót không nằm trong tập test); *(b)* mỗi ca hiện do **1 người duyệt** (có nhìn gợi ý AI) nên chưa đạt chuẩn 2 người gán nhãn độc lập theo R23a; *(c)* chuẩn gán giữa 2 người duyệt `cut_in` còn chênh (`21%` vs `40%`), và `271` ca người đi bộ được đổi từ sai sang đúng.

---

## 2. Cấu hình đo độ khớp mô phỏng (Tầng B & Tầng C — 5 loại tình huống)

- **Nhánh mã nguồn:** `main` (tích hợp bộ dò mặc định `rule_ml` `4.4.0+ml.20261211`, bản vá spawn/lane-change/timeout cho `CARLA OpenDRIVE` và nâng cấp visual `opendrive-scenery-v7`).
- **Bộ sinh kịch bản:** `road-geometry c2` (dựng trực tiếp bản đồ OpenDRIVE cong/giao lộ từ AV2, không quay hướng xe đứng/bò).
- **Policy vật lý & bám tốc độ:** `physics_limits.json` **`1.2.0`** (chính thức — R14a + R45: `1.5 m/s` ô tô, `0.5 m/s` người đi bộ liên tục `≥ 0.5 s`).
- **Tập đầu vào đo độ khớp Tầng B:** **79 scene** Argoverse 2 Motion Forecasting (`val`, gồm 61 scene trong `data/raw/val/` + 18 scene fixture kiểm thử), chạy bằng **detector mặc định `rule_ml` (`4.4.0+ml.20261211`, Luật nới lỏng + ML XGBoost)**:
  - Tổng thời gian xử lý `RealPipeline` (`esmini`): **`151.6 s`** | Scene đọc thành công: `79/79` (`scene_errors = 0`)
  - Event phát hiện (`rule_ml`): **`79`** (`geometry_rejected = 1`) → Mô phỏng `esmini` thành công: **`78/78`** (`100%` hình học AV2 thật `av2_c2` và Ego thật từ log: `38` `pedestrian_crossing`, `28` `cut_in`, `8` `hard_braking`, `3` `cut_out`, `1` `oncoming_intrusion`).

---

## 3. Tầng B — Độ khớp `Log thực ↔ esmini` (`rule_ml` + `road-geometry c2`, 5 loại, n = 78)

Toàn bộ `78/78` kịch bản đều sử dụng Ego thật từ log (`ego_synthetic = False`) và dựng trực tiếp trên bản đồ đường cong/giao lộ AV2 (`av2_c2`).

### 3.1. Phân vị sai số tổng thể (n = 78)

| Chỉ số | P25 | **P50 (Trung vị)** | P75 | **P90** |
|---|---:|---:|---:|---:|
| `ade` (m) | `0.17` | **`0.30`** | `0.57` | **`0.88`** |
| `rmse_lat` (m) | `0.14` | **`0.22`** | `0.41` | **`0.77`** |
| `speed_rmse_actor` (m/s) | `0.10` | **`0.18`** | `0.29` | **`0.41`** |
| `min_dist_error_abs` (m) | `0.02` | **`0.11`** | `0.25` | **`0.80`** |
| `conflict_match` — khớp chính xác | — | **`62/78` (79.5%)** | — | — |
| `conflict_match` — lệch ≤ 1 bậc | — | **`72/78` (92.3%)** | — | — |

> **Lưu ý về định nghĩa:** `min_dist` đo khoảng cách tâm-tới-tâm (`center-to-center`) nhất quán giữa log gốc và quỹ đạo `esmini`. `conflict_match` so sánh mức xung đột theo thứ tự `khong < nhe < nghiem_trong < va_cham`. Với `cut_out`, mức xung đột xét cả cặp `Ego–Obstacle`.

### 3.2. Phân rã theo 5 loại tình huống và kiểm tra vật lý R14a (`esmini`, n = 78)

| Loại tình huống | `n` | `ade` P50 / P90 (m) | `rmse_lat` P50 (m) | `speed_rmse_actor` P50 (m/s) | `min_dist_error_abs` P50 / P90 (m) | `conflict_match` chính xác / ≤ 1 bậc | R14a (`passed` / `warning`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `pedestrian_crossing` | 38 | `0.37` / `0.78` | `0.23` | **`0.13`** | `0.14` / `0.88` | `26/38` (68.4%) / `34/38` (89.5%) | `33` / `5` |
| `cut_in` | 28 | **`0.29`** / `0.83` | **`0.19`** | `0.20` | **`0.06`** / `0.36` | **`27/28` (96.4%)** / **`28/28` (100.0%)** | `22` / `6` |
| `hard_braking` | 8 | **`0.22`** / `1.41` | **`0.15`** | `0.29` | `0.17` / `0.24` | **`8/8` (100.0%)** / **`8/8` (100.0%)** | `7` / `1` |
| `cut_out` *(R58)* | 3 | `0.87` / `0.98` | `0.76` | `0.54` | **`0.03`** / `5.35` | `1/3` (33.3%) / `2/3` (66.7%) | `2` / `1` |
| `oncoming_intrusion` *(R57)* | 1 | `0.57` / `0.57` | **`0.16`** | `0.10` | **`0.04`** / `0.04` | `0/1` (0.0%) / `0/1` (0.0%) | `1` / `0` |

### 3.3. Tiến trình cải thiện độ khớp `Log ↔ esmini` qua các phiên bản

| Phiên bản pipeline | `n` (Tầng B) | `ade` P50 / P90 (m) | `rmse_lat` P50 (m) | `min_dist_err` P50 / P90 (m) | `conflict_match` chính xác / ≤ 1 bậc | R14a đạt vật lý |
|---|---:|---:|---:|---:|---:|---:|
| `3.0.0` — đường thẳng cũ (`03b7fde`, 3 loại) | 150 | `0.83` / `1.85` | `0.63` | `0.52` / `1.79` | — | — |
| `3.0.0` + `road-geometry c2` (3 loại) | 150 | `0.29` / `1.56` | `0.22` | `0.09` / `0.57` | — | — |
| `4.2.0` + `c2` (5 loại, `9b684c2`) | 36 | `0.23` / `0.88` | `0.19` | `0.08` / `0.31` | `30/36` (83.3%) / `32/36` (88.9%) | `27/36` (75.0%) |
| `4.4.0` + `c2` (5 loại, 79 scene) | 63 | `0.25` / `0.87` | `0.20` | `0.09` / `0.53` | `49/63` (77.8%) / `56/63` (88.9%) | `48/63` (76.2%) |
| **`rule_ml` (`4.4.0+ml`) + `c2` mới nhất (79 scene)** | **78** | **`0.30`** / **`0.88`** | **`0.22`** | **`0.11`** / **`0.80`** | **`62/78` (79.5%) / `72/78` (92.3%)** | **`65/78` (83.3%)** |

- **Nhận xét Tầng B:**
  1. **Detector `rule_ml` bắt được nhiều kịch bản hơn (`63 → 78`, +23,8%) mà vẫn giữ độ khớp sát log:** Toàn tập 78 kịch bản đạt `ade` P50 = **`0.30 m`** (giảm **64%** so với baseline đường thẳng `0.83 m`), `rmse_lat` P50 = **`0.22 m`**, và `min_dist_error_abs` P50 = **`0.11 m`**.
  2. **Chất lượng vật lý và mức xung đột đều tăng khi chuyển sang `rule_ml`:** Tỷ lệ đạt vật lý R14a tăng từ `76.2%` (`4.4.0`) lên **`83.3%` (`65/78`)**, tỷ lệ `conflict_match` lệch ≤ 1 bậc tăng từ `88.9%` lên **`92.3%` (`72/78`)** — riêng `cut_in` đạt **`28/28` (100%)** và `hard_braking` đạt **`8/8` (100%)**.
  3. **Hiệu năng chạy end-to-end:** Toàn bộ 79 scene AV2 (gồm đọc log, trích 177 đặc trưng ML + XGBoost, dựng OpenDRIVE `c2`, sinh `.xosc` và mô phỏng `esmini`) hoàn tất trong **`151.6 s`** (~1,9 s/scene, `0` lỗi).

---

## 4. Tầng C — Độ khớp `esmini ↔ CARLA (OpenDRIVE)` & Ma trận `R14a × V3` (n = 30)

### 4.1. Tập thử nghiệm và tỷ lệ chạy thành công trên `CARLA (OpenDRIVE)`

- **Môi trường CARLA:** CARLA `0.9.16`, ScenarioRunner `0.9.16`, dựng trực tiếp bản đồ nguồn AV2 `.xodr` qua `generate_opendrive_world` (visual `opendrive-scenery-v7` với thảm cỏ xanh, đèn đường, công trình `00_Opt`, nắng `15°`), quay đồng thời 3 camera (`chase`, `driver`, `top`) + ghi `control_log.csv`.
- **Quy tắc R59:** `oncoming_intrusion` hiện chưa hỗ trợ CARLA nên chỉ đánh giá ở Tầng B (`esmini`); 4 loại còn lại (`cut_in`, `hard_braking`, `pedestrian_crossing`, `cut_out`) được lấy mẫu tối đa 10 ca/loại để kiểm chứng Tầng C (`n = 30`).

| Loại tình huống | Ứng viên thử | Chạy thành công & đủ 3 video + `control_log.csv` | Lỗi spawn / lane-change / timeout |
|---|---:|---:|---|
| `cut_in` | 10 | **`10/10` (100.0%)** | `0` |
| `pedestrian_crossing` | 10 | **`10/10` (100.0%)** | `0` |
| `hard_braking` | 5 | **`5/5` (100.0%)** | `0` |
| `cut_out` *(R58)* | 5 | **`5/5` (100.0%)** | `0` |
| `oncoming_intrusion` *(R57)* | — | — | Chưa hỗ trợ CARLA (R59) |
| **Tổng (4 loại hỗ trợ CARLA)** | **30** | **`30/30` (100.0%)** | **`0` lỗi** |

> **Cải thiện độ ổn định kỹ thuật:** So với đợt đo `CARLA (OpenDRIVE)` trước đó (`9/20 = 45.0%` do 5 lỗi spawn/lane-change và 6 timeout), sau khi bổ sung bảo vệ `"Obstacle"` & `ground_projection` trong `_prune_opendrive_bg_actors`, fallback `ChangeActorLateralMotion` tại mép giao lộ AV2 và khóa `OpenScenario.timeout` theo `duration + 2 s`, tỷ lệ chạy thành công đã đạt **`30/30` (`100.0%`)** (thời gian trung bình ~30–40 s/ca).

### 4.2. Ma trận phân rã `R14a × V3` (policy chính thức `1.2.0`, n = 30)

| Ô ma trận | Số ca | Tỷ lệ | Ý nghĩa |
|---|---:|---:|---|
| `R14a_Pass__V3_Pass` | **9** | 30.0% | `esmini` đạt vật lý và `CARLA (OpenDRIVE)` bám tốc độ đạt |
| `R14a_Pass__V3_Fail` | **13** | 43.3% | `esmini` đạt, nhưng CARLA có đoạn trượt bám tốc độ (> `1.5 m/s` ô tô hoặc > `0.5 m/s` người đi bộ trong `≥ 0.5 s`) |
| `R14a_Fail__V3_Fail` | **7** | 23.3% | Cả R14a (`esmini`) lẫn V3 (`CARLA`) cùng phát hiện bất thường động học |
| `R14a_Fail__V3_Pass` | **1** | 3.3% | R14a cảnh báo trên `esmini`, nhưng CARLA vẫn bám được trong ngưỡng V3 |

- **Sai số khoảng cách nhỏ nhất `min_dist_error_carla` (`|min_dist_CARLA − min_dist_esmini|`, n = 30):**
  - P25 = `0.14 m` / **P50 = `0.68 m`** / P75 = `4.44 m` / P90 = `10.92 m`
- **Sai số quỹ đạo tương đối `rel_ade_carla_vs_esmini` (n = 30):**
  - P25 = `0.83 m` / **P50 = `1.35 m`** / P75 = `3.51 m` / P90 = `10.83 m`
- **Độ khớp mức xung đột `CARLA (OpenDRIVE) ↔ esmini`:** khớp chính xác **`21/30` (70.0%)**, lệch ≤ 1 bậc **`23/30` (76.7%)**.

### 4.3. Phân rã Tầng C theo từng loại tình huống (`CARLA OpenDRIVE`, n = 30)

| Loại tình huống | `n` | V3 cảnh báo (`1.2.0`) | `min_dist_error_carla` P50 / P90 (m) | `rel_ade` P50 (m) | `conflict_match` (`CARLA ↔ esmini`) chính xác / ≤ 1 bậc | Phân bố 4 ô (`P/P`, `P/F`, `F/F`, `F/P`) |
|---|---:|---:|---:|---:|---:|---|
| `pedestrian_crossing` | 10 | `4/10` (40%) | **`0.27`** / `2.83` | **`0.57`** | **`8/10` (80%)** / `8/10` (80%) | `6` / `1` / `3` / `0` |
| `hard_braking` | 5 | `2/5` (40%) | **`0.57`** / `8.32` | `1.58` | **`5/5` (100%)** / `5/5` (100%) | `2` / `2` / `0` / `1` |
| `cut_in` | 10 | `9/10` (90%) | `2.54` / `10.61` | `1.70` | `7/10` (70%) / `7/10` (70%) | `1` / `7` / `2` / `0` |
| `cut_out` *(R58)* | 5 | `5/5` (100%) | `4.55` / `10.21` | `3.14` | `1/5` (20%) / `3/5` (60%) | `0` / `3` / `2` / `0` |

### 4.4. Nhận xét Tầng C

1. **`CARLA (OpenDRIVE)` đạt độ ổn định tuyệt đối (`30/30 = 100%`) và độ khớp hình học vượt trội:** Nhờ giữ nguyên bản đồ cong/giao lộ AV2, sai số khoảng cách trung vị `min_dist_error_carla` toàn tập đạt **`0.68 m`** (giảm **64,4%** so với baseline `Town05` đường thẳng `1.91 m` trước đây), và `rel_ade` trung vị chỉ **`1.35 m`**.
2. **`pedestrian_crossing` và `hard_braking` đạt độ chân thực cao nhất trên `CARLA OpenDRIVE`:** `pedestrian_crossing` (`n = 10`) đạt `min_dist_error_carla` P50 = **`0.27 m`**, `rel_ade` P50 = **`0.57 m`**, `conflict_match` = **`80%`**; `hard_braking` (`n = 5`) đạt `min_dist_error_carla` P50 = **`0.57 m`** và `conflict_match` chính xác **`5/5` (`100%`)**.
3. **Giá trị dự báo của R14a (`esmini`) đối với V3 (`CARLA`):** Trong `8` ca có cảnh báo R14a trên `esmini`, có **`7/8` (`87.5%`)** tiếp tục kích hoạt cảnh báo trượt tốc độ V3 trên CARLA (`R14a_Fail__V3_Fail = 7`, `R14a_Fail__V3_Pass = 1`).
4. **Điểm đặc thù ở `cut_in` và `cut_out`:** Do có thao tác đổi làn ngang dưới bộ điều khiển vòng kín + động lực học thân xe CARLA (đặc biệt `cut_out` có 3 xe tương tác gần nhau `Ego`–`Actor`–`Obstacle`), V3 vẫn ghi nhận nhiều đoạn lệch tốc độ tạm thời (> `1.5 m/s` trong `≥ 0.5 s`); các cảnh báo V3 này hiển thị minh bạch trong Hàng duyệt dưới dạng **cảnh báo tham khảo không chặn duyệt** để reviewer kiểm tra trực quan.

---

## 5. Phương pháp luận Benchmark & So sánh với chuẩn ngành

### 5.1. Tên gọi chuyên ngành của phương pháp benchmark nhóm đang dùng

Trong kỹ thuật kiểm thử xe tự hành và ADAS (theo hệ tiêu chuẩn **ISO 34502** — *Scenario-based safety evaluation framework*, **ISO 21448 SOTIF**, dự án **PEGASUS** và chuẩn **ASAM OpenSCENARIO / OpenDRIVE**), bộ benchmark tổng hợp của nhóm bao phủ trọn vẹn **4 lớp kiểm chứng chuẩn công nghiệp**:

1. **Scenario Extraction / Event Detection Evaluation (Đánh giá chất lượng phát hiện sự kiện — Tầng A: `Rule 4.4.0` vs `Luật nới lỏng + ML`):**
   - Đo độ chính xác (`Precision`), độ phủ (`Recall`), `F1` và khoảng tin cậy Wilson 95% trên tập test chia tách theo log độc lập do người duyệt nhãn.
2. **Real-to-Sim Trajectory Replay Fidelity (Kiểm chứng độ trung thực tái hiện quỹ đạo từ log thực sang mô phỏng — Tầng B: `Log ↔ esmini`):**
   - Đo mức độ bảo toàn hình học (`ADE`, `RMSE_lat`), động học (`speed_rmse_actor`) và ngữ nghĩa an toàn (`min_dist_error_abs`, `conflict_match` theo thang `TTC`) khi nén dữ liệu cảm biến thực tế thành kịch bản tham số hóa **ASAM OpenSCENARIO**.
3. **Kinematic & Physical Plausibility Verification (Kiểm chứng tính hợp lý động học & vật lý — `R14a` trên `esmini`):**
   - Kiểm tra quỹ đạo sinh ra có vi phạm giới hạn vật lý khả thi của phương tiện và người đi bộ hay không (vận tốc, gia tốc dọc/ngang, vòng tròn ma sát Kamm, độ giật `jerk`, va chạm/chồng hình lúc khởi tạo, nhảy bước vị trí/tốc độ).
4. **Cross-Simulator Consistency / Back-to-Back Verification (Kiểm chứng nhất quán liên trình mô phỏng — Tầng C: `esmini ↔ CARLA OpenDRIVE` với `V3`):**
   - So sánh đối chứng giữa một **kinematic reference simulator** (`esmini`, bám sát lệnh OpenSCENARIO gần như lý tưởng) với một **physics-based 3D simulator** (`CARLA 0.9.16` + `ScenarioRunner`, có động lực học thân xe, lực phanh, ma sát lốp, điều khiển vòng kín) trên **cùng một bản đồ OpenDRIVE AV2**.

### 5.2. So sánh với các benchmark & nền tảng kiểm thử ADAS/AV phổ biến

| Benchmark / Nền tảng | Đối tượng đánh giá chính | Các chỉ số tiêu biểu | Điểm khác biệt & Giá trị riêng của Benchmark ScenarioMiner (ADAS-24) |
|---|---|---|---|
| **Waymo Open Sim Agents Challenge (WOSAC)** | Đánh giá *mô hình AI sinh tác nhân giao thông* (closed-loop multi-agent realism) | `ADE / minADE`, phân phối động học (tốc độ, gia tốc), va chạm, rời đường (`off-road`) | WOSAC chấm mô hình học sâu sinh hành vi ngẫu nhiên trên log nội bộ Waymo; **ScenarioMiner** kiểm chứng trực tiếp **kịch bản chuẩn mở ASAM OpenSCENARIO + OpenDRIVE** sinh từ log công khai AV2 — chạy được ngay trên các simulator công nghiệp (`esmini`, `CARLA`). |
| **nuPlan Benchmark** | Đánh giá *thuật toán lập kế hoạch (Planner)* ở chế độ open-loop & closed-loop | `ADE/FDE`, tuân thủ làn, thoải mái (`jerk`, gia tốc), `TTC`, va chạm | nuPlan chấm *xe tự hành (Ego planner)* trên 1 simulator riêng; **ScenarioMiner** chấm *chất lượng kịch bản đầu vào* (đảm bảo tình huống test không bị méo trước khi đem đi chấm planner) và đối chứng chéo **2 trình mô phỏng độc lập** (`esmini` ↔ `CARLA`). |
| **CARLA Leaderboard** | Đánh giá *tác nhân lái tự động (Autonomous Driving Agent)* chạy tuyến đường trên bản đồ CARLA | `Route Completion`, `Infraction Score`, `Driving Score` | CARLA Leaderboard không đo sai số so với log lái xe thật ngoài đời; **ScenarioMiner** giữ liên kết định lượng xuyên suốt 3 tầng **`Log thực AV2 ↔ esmini ↔ CARLA OpenDRIVE`**, chứng minh rõ từng mét sai số đến từ đâu (hình học đường, nội suy tốc độ, hay vật lý phanh CARLA). |
| **ScenarioNet / MetaDrive** | Nền tảng tổng hợp & phát lại kịch bản từ nhiều bộ dữ liệu (Waymo, nuScenes, AV2) | Tỷ lệ phát lại thành công, va chạm, độ lệch quỹ đạo trên 1 engine (MetaDrive) | ScenarioNet chạy trên engine riêng (không xuất chuẩn công nghiệp `.xosc`/`.xodr` cho `esmini` & `CARLA 0.9.16`). **ScenarioMiner** vừa xuất chuẩn ASAM, vừa đo **tính bảo toàn mức độ nguy hiểm (`conflict_match`)** và **tương thích liên simulator (`R14a × V3`)**. |
| **Bộ công cụ thương mại (Applied Intuition, IPG CarMaker, Foretellix)** | Xác thực kịch bản quy mô công nghiệp (ISO 34502 / ASAM OpenSCENARIO) | Kiểm tra tính hợp lệ schema, giới hạn động học (Kamm circle, jerk), tương thích đa simulator, truy vết log gốc | Nhóm xây dựng lại đúng tư duy kiểm chứng công nghiệp này ở quy mô mở & minh bạch hoàn toàn: định nghĩa rõ phân vị `P25/P50/P75/P90`, đo tác động trực tiếp khi nâng cấp `road-geometry c2` (−70% đến −83% sai số) và `CARLA OpenDRIVE` (`30/30 = 100%` pass, giảm 64% `min_dist_err` so với Town05). |

> **Tóm tắt giá trị cốt lõi của benchmark nhóm:** Thay vì chỉ đánh giá bằng cảm tính ("video chạy đẹp"), bộ benchmark định lượng đủ cả **3 câu hỏi bắt buộc trong kiểm thử ADAS chuyên nghiệp**: *(1) Kịch bản có giữ đúng bản chất tình huống ngoài đời thật không? (Real-to-Sim Fidelity)*, *(2) Quỹ đạo có hợp lý về mặt vật lý không? (Kinematic Plausibility — R14a)*, và *(3) Kịch bản có chạy nhất quán khi chuyển từ simulator nhẹ sang simulator vật lý 3D trên cùng bản đồ OpenDRIVE không? (Cross-Simulator Consistency — V3)*.

---

## 6. Chú thích các chỉ số và thuật ngữ

| Chỉ số / Thuật ngữ | Đơn vị | Ý nghĩa |
|---|---:|---|
| **`Precision` / `Recall` / `F1`** | `0..1` | Chỉ số đánh giá bộ phát hiện (Tầng A): `Precision = TP / (TP + FP)` (tỷ lệ báo đúng trong các ca báo ra), `Recall = TP / (TP + FN)` (tỷ lệ bắt được trong các ca đúng thật), `F1 = 2·P·R / (P + R)` (trung bình điều hòa cân bằng cả hai). |
| **Khoảng tin cậy 95% (Wilson)** | `0..1` | Khoảng ước lượng thống kê cho tỷ lệ `Precision`/`Recall` trên cỡ mẫu hữu hạn; hai phương pháp có khoảng không chồng nhau thể hiện chênh lệch có ý nghĩa thống kê. |
| **`P25 / P50 / P75 / P90`** | theo chỉ số | Các mốc phân vị (percentile) khi xếp sai số từ nhỏ đến lớn: **P50** là trung vị (mức sai số điển hình, không bị vài ca ngoại lai kéo méo); **P25–P75** là khoảng của 50% ca ở giữa; **P90** cho biết mức sai số ở nhóm 10% ca xấu nhất. |
| **`ade`** *(Average Displacement Error)* | m | Khoảng cách lệch vị trí tương đối trung bình giữa quỹ đạo mô phỏng (`esmini`) và quỹ đạo log gốc theo từng mốc thời gian `t` (quy về hệ quy chiếu cố định ban đầu `h0` của Ego). Càng nhỏ càng sát log. |
| **`rel_ade`** *(Relative ADE)* | m | Khoảng cách lệch trung bình của vector vị trí tương đối `(Actor − Ego)` giữa `CARLA (OpenDRIVE)` và `esmini` trên các mốc thời gian trùng khớp. |
| **`rmse_lat`** | m | Sai số bình phương trung bình gốc theo **phương ngang** (lệch làn giữa mô phỏng và log gốc). |
| **`speed_rmse_actor`** | m/s | Sai số bình phương trung bình gốc về **tốc độ** của đối tượng gây tình huống (`Actor`) giữa `esmini` và log gốc. |
| **`min_dist_error_abs`** | m | Độ lệch tuyệt đối của khoảng cách gần nhất giữa Ego và Actor (`|min_dist_esmini − min_dist_log|`), đo **tâm-tới-tâm** (`center-to-center`) nhất quán ở cả hai bên. |
| **`min_dist_error_carla`** | m | Độ lệch tuyệt đối của khoảng cách gần nhất giữa `CARLA (OpenDRIVE)` và `esmini` (`|min_dist_CARLA − min_dist_esmini|`). |
| **`conflict_match`** | số ca / % | Mức độ khớp về cấp độ xung đột giữa hai tầng theo thang 4 bậc tăng dần: `khong < nhe < nghiem_trong < va_cham` (dựa trên va chạm hộp bao và `min_ttc`). Báo cáo cả tỷ lệ **khớp chính xác** (`lệch = 0`) và **lệch ≤ 1 bậc**. |
| **R14a (`esmini`)** | `passed` / `warning` | Bộ kiểm tra giới hạn vật lý (tốc độ, gia tốc, vòng tròn ma sát Kamm, độ giật) chạy trên quỹ đạo `esmini`; chỉ là cảnh báo tham khảo, không chặn duyệt. |
| **V3 (`CARLA`, R45)** | `passed` / `warning` | Kiểm tra độ bám tốc độ của CARLA so với `esmini` (`TRACKING_ERROR`, policy chính thức `1.2.0`): cảnh báo khi `|v_CARLA(t) − v_esmini(t)|` vượt **`1.5 m/s`** (ô tô) hoặc **`0.5 m/s`** (người đi bộ) kéo dài liên tục **`≥ 0.5 s`**. |
