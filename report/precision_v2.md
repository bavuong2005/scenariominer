# Precision bộ dò v2 theo mẫu ứng viên (av2_val)

Detector `av2-rule-detector` 2.0.0 (`apps/api/scenariominer/pipeline_core/detect.py`, port từ `run01_batch.py` bộ dò v2). Gán nhãn ngày 2026-11-18 trên Argoverse 2 Motion Forecasting, split val (24 988 scenario).

## Kết quả

| Loại | Đã xem | Đúng (TP) | Sai (FP) | Precision | CI95 (Wilson) |
|---|---:|---:|---:|---:|---|
| `cut_in` | 40 | 28 | 12 | 0,70 | [0,55; 0,82] |
| `hard_braking` | 40 | 40 | 0 | 1,00 | [0,91; 1,00] |
| `pedestrian_crossing` | 40 | 39 | 1 | 0,975 | [0,87; 1,00] |

Tách theo `near_edge` (sự kiện chạm 1,5 s đầu/cuối log):

| Loại | `near_edge` | Đã xem | Precision | CI95 |
|---|---|---:|---:|---|
| `cut_in` | không | 25 | 0,64 | [0,45; 0,80] |
| `cut_in` | có | 15 | 0,80 | [0,55; 0,93] |
| `pedestrian_crossing` | không | 8 | 1,00 | [0,68; 1,00] |
| `pedestrian_crossing` | có | 32 | 0,969 | [0,84; 0,99] |

Cả 40 ca `hard_braking` trong mẫu đều không chạm mép.

**Recall: chưa đo.** Nhãn chỉ có ở chỗ detector đã đề xuất, nên không biết detector bỏ sót bao nhiêu (R23a).

## Cách đo

1. **Mẫu:** từ `events.csv` của bộ dò v2, lấy ngẫu nhiên 40 ứng viên mỗi loại (`random_state=42`, `run_local/agg01.py`).
2. **Gán nhãn:** LLM (Claude) đề xuất TP/FP kèm lý do và hình quỹ đạo, sau đó một người gán nhãn duyệt từng ca. Kết quả lưu ở `llm_labels_v2.csv` của nguồn, cột `human_label`.
3. **Chuyển sang bảng Label** (`docs/data_model.md`, mục Label):
   - `report/labels/av2_val_labels_v2.csv`: 107 nhãn đúng. Gồm `scene_id`, `event_type`, `track_ids` (actor; cut-in thêm xe bị chen), `start_time`/`end_time` (giây, `timestep × 0,1`). `run_id` để trống vì nhãn gắn dataset.
   - `report/labels/av2_val_reviewed_predictions_v2.csv`: 120 ứng viên đã được xem.
4. **Ghép theo R23:** cùng loại, cùng scene, actor giao nhau, IoU thời gian ≥ `EVAL_TIME_OVERLAP = 0.5`. Ứng viên không ghép được là FP. Kết quả không đổi khi đặt ngưỡng 0,1 hoặc 0,9, vì mỗi nhãn chính là khoảng thời gian của ứng viên đã xem.
5. **Tái lập:**

   ```bash
   cd apps/api
   python -m scenariominer.pipeline_core.evaluation ../../report/labels/av2_val_labels_v2.csv \
       ../../report/labels/av2_val_reviewed_predictions_v2.csv --overlap 0.5
   ```

**Chọn nguồn nhãn:** hai file `label_checkpoints*.sqlite` là checkpoint LangGraph của lần gán nhãn v1. Cả 120 thread trong đó (`label-E…`) trùng ID với `events_v1.csv` / `llm_labels.csv` (bộ dò cũ) và không trùng ID nào của v2. Vì vậy chúng không dùng cho số v2. Còn `llm_labels_v2.csv` khớp 120/120 với `events.csv` v2 theo `event_id` + `scenario_id` + `actor_id`.

## Giới hạn đã biết

- **Cut-in thấp nhất (0,70).** FP chủ yếu là hai xe nối đuôi qua nút giao hoặc đường cong, khi hướng xe đổi làm lệch ngang dao động mà không có chuyển làn thật. Cut-in không chạm mép còn thấp hơn (0,64). Cần sửa detector trước khi tin số lượng cut-in.
- **Một người gán nhãn, có LLM gợi ý.** 115/120 ca người duyệt giữ nguyên đề xuất của LLM. Mức đồng ý LLM–người là 0,95 (cut-in), 1,00 (hard braking), 0,925 (pedestrian). Chưa có người gán nhãn thứ hai nên chưa đo được độ đồng thuận giữa người với người.
- **Mẫu nhỏ.** 40 ca mỗi loại; CI95 rộng tới ±0,14 với cut-in.
- **Phiên bản detector.** Số trên đo cho bộ dò v2. `baseline_report_val_full.md` (2026-11-17) là số của bộ dò v1, nên số ứng viên ở đó khác v2.
