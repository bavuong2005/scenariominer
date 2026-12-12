# ADAS-24 ScenarioMiner — Báo cáo baseline end-to-end

Argoverse 2 Motion Forecasting · 24988 scenario · tạo lúc 2026-11-17 18:04 (UTC+0000)

| Chỉ số | Ý nghĩa |
|---|---|
| **13209** | ứng viên sự kiện phát hiện |
| **952** | kịch bản .xosc sinh ra |
| **100.0%** | chạy hợp lệ trong esmini |
| **1.27 m** | ADE trung vị (đường thẳng) |

## 1. Pipeline

Log AV2 (parquet + map) → Chuẩn hoá: lọc, đổi gốc, làm mượt, 2 kênh tốc độ → Gán làn theo hướng → Detector luật (cặp actor) → Tham số logic → .xosc/.xodr → esmini → Chỉ số + thư viện

## 2. Dữ liệu

| thành phố | số scenario |
|---|---:|
| miami | 6654 |
| pittsburgh | 5329 |
| austin | 5324 |
| washington-dc | 3202 |
| dearborn | 3066 |
| palo-alto | 1413 |

Tất cả scenario đọc được và đủ 110 frame; AV đứng yên ở 16.5% scenario, nên định nghĩa sự kiện theo **cặp actor**, không theo ego.

## 3. Phát hiện tình huống

| loại | số ứng viên | số scenario | % scenario |
|---|---:|---:|---:|
| cut_in | 178 | 173 | 0.7 |
| hard_braking | 1191 | 1078 | 4.3 |
| pedestrian_crossing | 11840 | 6075 | 24.3 |
| lane_change (tham chiếu) | 3467 | 2849 | 11.4 |

> Các con số trên là số ứng viên của **bộ dò v1**, chưa phải số tình huống đúng. Precision đã đo cho **bộ dò v2** (detector đang dùng trong `apps/api`) trên mẫu 40 ứng viên/loại có nhãn tay: `cut_in` 0,70 [0,55; 0,82], `hard_braking` 1,00 [0,91; 1,00], `pedestrian_crossing` 0,975 [0,87; 1,00] (CI95 Wilson). Cách đo, nguồn nhãn và giới hạn ở [`precision_v2.md`](precision_v2.md). Recall **chưa đo**.

## 4. Sinh kịch bản và mô phỏng

| loại | số kịch bản | XML hợp lệ | chạy hợp lệ | ADE trung vị (m) | tỉ lệ ADE &lt; 2 m | ego tổng hợp | đường cong |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cut-in | 178 | 1 | 1 | 1.51 | 0.596 | 0 | 0.185 |
| Hard braking | 374 | 1 | 1 | 1.48 | 0.604 | 0.794 | 0.104 |
| Pedestrian crossing | 400 | 1 | 1 | 1.06 | 0.682 | 0.657 | 0.297 |

![Phân bố ADE theo loại sự kiện, tách đường thẳng và cong / nút giao](figures/ade_histogram.png)

![Quỹ đạo log (nét liền) so với esmini (nét đứt) theo loại sự kiện](figures/trajectory_log_vs_esmini.png)

## 5. Quét tham số và vùng nguy hiểm

Mỗi kịch bản logic (tối đa 10/loại) sinh lưới 3×3 theo hai tham số chính (hệ số 0,8 / 1,0 / 1,2). Ô đỏ = tỉ lệ biến thể có khoảng cách &lt; 2.0 m hoặc TTC &lt; 1,5 s (ego không phản ứng).

![Tỉ lệ nguy hiểm theo lưới tham số: gap0 với lc_duration, brake_decel và ped_v](figures/danger_heatmap.png)

## 6. Độ đa dạng

| loại | số kịch bản | còn lại sau loại trùng | số cụm HDBSCAN | ca lẻ | k/c tới láng giềng gần nhất |
|---|---:|---:|---:|---:|---:|
| Cut-in | 178 | 174 | 1 | 82 | 0.82 |
| Hard braking | 374 | 173 | 2 | 49 | 0.31 |
| Pedestrian crossing | 400 | 191 | 2 | 93 | 0.47 |

## 7. Thời gian xử lý

Sinh + mô phỏng: 69.8 s cho 952 kịch bản (0.07 s/kịch bản); quét tham số: 21.5 s cho 270 biến thể.

## 8. Nhận xét chính

- **Cut-in**: 178 ứng viên trong 173/24988 scenario (0.7%).
- **Hard braking**: 1191 ứng viên trong 1078/24988 scenario (4.3%).
- **Pedestrian crossing**: 11840 ứng viên trong 6075/24988 scenario (24.3%).
- Tỉ lệ kịch bản chạy hợp lệ trong esmini: **100.0%** (952/952); quét tham số: 100.0% của 270 biến thể.
- Sai số tái hiện (ADE trung vị) trên đường thẳng: **1.27 m**; ca đường cong/nút giao chiếm 20.1% và sai số lớn hơn nhiều — giới hạn của mẫu đường thẳng.
- Hard braking: 79.4% ca không có xe đi sau trong log ⇒ dùng ego tổng hợp; 26 sự kiện bị loại vì gia tốc vô lý (&lt; −10 m/s²).
- Quét tham số Cut-in: tỉ lệ nguy hiểm đổi 3%→23% theo `gap0` nhưng chỉ 7%→17% theo `lc_duration` ⇒ `gap0` là tham số chi phối.
- Quét tham số Hard braking: tỉ lệ nguy hiểm đổi 40%→50% theo `gap0` nhưng chỉ 43%→43% theo `brake_decel` ⇒ `gap0` là tham số chi phối.
- Quét tham số Pedestrian crossing: tỉ lệ nguy hiểm đổi 73%→90% theo `gap0` nhưng chỉ 80%→87% theo `ped_v` ⇒ `gap0` là tham số chi phối.
- Pedestrian: 209/400 kịch bản trùng tham số với kịch bản khác (loại trùng giúp thư viện gọn hơn).

## 9. Kế hoạch tiếp theo

1. **Gán nhãn (tuần 2):** đã xong phần precision cho bộ dò v2 (xem [`precision_v2.md`](precision_v2.md)). Còn lại: đo recall bằng pool (detector chặt + nới lỏng) và 20–30 scenario ngẫu nhiên xem toàn bộ; thêm người gán nhãn thứ hai.
2. **Sửa detector theo số liệu:** gộp các đoạn pedestrian của cùng một người cách nhau &lt; 1 s và nhóm người qua đường cùng lúc (gần một nửa ca pedestrian trùng tham số); đưa ngưỡng gia tốc vô lý (&lt; −10 m/s²) vào ngay detector hard braking; nới gap cut-in lên 40 m rồi kiểm tra lại bằng nhãn.
3. **Thêm loại thứ 4 — xe đi ngược chiều:** xe nằm trong làn nhưng hướng lệch &gt; 135° so với làn trong ≥ 1 s.
4. **Mở rộng dữ liệu cho cut-in:** trên 5.000 scenario val, cut-in chỉ chiếm ~0,5% (thấp hơn 1,5% ở tập 607) ⇒ cần ~10.000 scenario, hoặc nới định nghĩa (gap 40 m) rồi kiểm bằng nhãn, để có ≥ 40 ca; đồng thời đo thời gian xử lý theo số log (yêu cầu nâng cao).
5. **Cải thiện mẫu kịch bản:** ca đường cong/nút giao (~25%) cần đường lấy từ hình học làn AV2 thay vì đường thẳng, hoặc tách khỏi thư viện chính; khai báo tham số trong .xosc bằng ParameterDeclarations để mỗi file là một kịch bản logic thật.
6. **Ego có phản ứng (tuỳ chọn):** thêm bộ điều khiển ACC/AEB đơn giản trong esmini để bản đồ "vùng nguy hiểm" phản ánh hành vi có ADAS thay vì ego không phản ứng.
7. **Web app (tuần 3):** FastAPI đọc `scenario_library.csv` vào PostgreSQL + pgvector (tìm theo tag và mô tả), giao diện React với 2 vai trò (kỹ sư kịch bản, người duyệt) và luồng trạng thái draft → pending → approved / rejected / needs_changes.
8. **Báo cáo cuối (tuần 4):** precision/recall theo loại, tỉ lệ hợp lệ, ADE, độ đa dạng, thời gian xử lý, và các giới hạn đã biết.

> Lấy mẫu tối đa 400 sự kiện mỗi loại để sinh kịch bản: Pedestrian crossing 400/11840, Hard braking 400/1191, Cut-in 178/178.

Giả định mẫu: đường thẳng 2 làn/chiều rộng 3,5 m; ego bám tốc độ log mỗi 1 s, không phản ứng; sai số đo trên vị trí tương đối actor–ego. Dữ liệu: Argoverse 2 (CC BY-NC-SA 4.0).
