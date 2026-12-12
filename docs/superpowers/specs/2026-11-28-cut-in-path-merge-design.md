# Cut-in theo đường đi thực tế (detector 3.0.0) — thiết kế ngắn

Luật chuẩn: `docs/rules.md` R43 (và R1a đã sửa). File này chỉ ghi lý do chọn hướng và phần để lại cho người code.

## Mục đích

Nâng recall cut-in của baseline 1. Trên 3.000 scene AV2 val (2026-11-28), detector cut-in dựa làn ước tính chỉ bắt ~14% số cut-in thật mà hai detector (dựa làn + theo đường đi của `scenariominer-probe`) cùng tìm ra; logic theo đường đi bắt ~95%. Nguồn số: so sánh trên `Data/val` (seed 42) và review hình 105 ca cut-in; nhãn do Claude xem hình, chưa phải nhãn người.

- **Mục tiêu:** cut-in kiểu chen làn / nhập dòng (`merge` của probe) trên track `object_category ≥ 1`.
- **Không làm:** kiểu `cross` (cắt ngang, 0/15 ca là chen làn) và `enter` (0/15); track mảnh `cat = 0`; đổi hard braking, pedestrian crossing, generator `.xosc`.
- **Thất bại dù chạy được:** event thiếu trường mà `logical.py` / `candidate_filter.py` cần, làm hỏng sinh `.xosc` hoặc baseline 2.

## Các hướng đã cân nhắc

| Hướng | Được | Mất |
|---|---|---|
| Gộp dựa làn + theo đường đi (v2.1) | Recall cao nhất | Hai logic song song, phải khử trùng |
| **Thay hẳn bằng theo đường đi (v3) — đã chọn** | Một logic, đơn giản | Mất ~5% ca thật chỉ detector dựa làn bắt |
| Thêm lựa chọn detector thứ ba cho mỗi Run | Baseline 1 không đổi | Sửa form, API, data model |

Người dùng chọn thay hẳn.

## Quyết định (do Claude đề xuất, người dùng duyệt)

- Viết lại logic trên tiền xử lý hiện có của P-055 (`preprocess_tracks`, SG 9 frame), **không** port QA của probe. Số đo sẽ khác lần review; đo lại precision theo R23a.
- Cả xe chen lẫn xe bị chen phải `cat ≥ 1` (xe bị chen thành ego trong `.xosc`).
- Bỏ `CUTIN_GAP_MAX`; thay bằng THW ≤ 2 s.
- Event giữ trường cũ; `from_lane`/`to_lane` để trống; cửa sổ ±1,5 s quanh lúc vào đường đi.

## Để lại cho người code

- Hằng số mới trong `DETECTOR_CFG` (tên theo probe: `CI_THW`, `CI_LOOKBACK`, …), ghi vào `detector_config`.
- Kích thước mặc định theo loại xe AV2 (`vehicle`, `bus`, `motorcyclist`).
- Golden JSON của fixture `3840ea5e…` trong `apps/api/tests` sẽ đổi phần cut-in; cập nhật có chủ đích.
- Sau khi code: chạy lại so sánh trên mẫu val, gán nhãn 40 ca cut-in (R23a), cập nhật `report/`.
