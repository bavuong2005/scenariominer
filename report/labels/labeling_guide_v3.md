# Hướng dẫn gán nhãn ứng viên detector 3.0.0 (cut-in, hard braking, pedestrian crossing)

Mỗi file CSV dưới đây là danh sách ứng viên mà detector `av2-rule-detector` 3.0.0 tìm được trên Argoverse 2 val (6.000 scene ngẫu nhiên). Hình của từng dòng nằm ở `report/labels/v3_label_figs/<event_id>.png`.

| File | Loại | Mã dòng |
|---|---|---|
| `report/labels/av2_val_cutin_v3_sample.csv` | cut-in | `V3C…` |
| `report/labels/av2_val_hard_braking_v3_sample.csv` | hard braking | `V3H…` |
| `report/labels/av2_val_pedestrian_v3_sample.csv` | pedestrian crossing | `V3P…` |

## Điền gì

| Cột | Giá trị |
|---|---|
| `human_label` | `TP` nếu đúng là loại tình huống đó theo định nghĩa bên dưới; `FP` nếu không; `?` nếu hình không đủ để quyết |
| `label_note` | Một câu lý do ngắn, bắt buộc với `FP` và `?` |

Không sửa các cột khác, không thêm/xoá/sắp xếp lại dòng.

---

# 1. Cut-in

## Đọc hình (cut-in)

- **Ô trái:** quỹ đạo nhìn từ trên xuống, trong hệ tọa độ của **xe bị chen (xanh)** tại giữa cửa sổ event: xe xanh ở gốc, chạy theo trục x dương (sang phải). Xe đỏ là **xe chen**. Đường xám nhạt là ranh giới làn của bản đồ; đường xám đậm hơn là xe khác. Số cạnh chấm là giây kể từ đầu log. Đoạn tô đậm là cửa sổ event (±1,5 s quanh lúc xe đỏ vào đường đi của xe xanh).
- **Ô phải:** tốc độ hai xe (m/s) theo thời gian; vùng cam là cửa sổ event. Tiêu đề ô phải ghi "gap lúc vào": đây là **khoảng cách tâm–tâm** giữa hai xe, không phải khoảng hở giữa hai cản (khoảng hở ≈ gap − 4,6 m với hai ô tô).

## Định nghĩa cut-in (TP)

Tất cả các ý sau đúng:

1. **Xe đỏ đi từ làn bên cạnh** (hoặc từ bên cạnh, khi không có vạch làn) **vào hẳn đường đi phía trước xe xanh**.
2. **Sát:** lúc vào, xe đỏ ở phía trước và đủ gần để ảnh hưởng xe xanh. Detector đã lọc theo khoảng hở cản–cản ≤ 2 s tính theo tốc độ xe xanh, nên **không cần đo lại ngưỡng 2 s**: chỉ ghi FP "quá xa" khi xe đỏ rõ ràng ở xa (khoảng hở cản–cản trên khoảng 3 s, ví dụ trên 30 m khi xe xanh chạy 10 m/s). Ca nằm quanh 2–3 s mà đủ các ý khác thì ghi TP, không ghi `?`.
3. **Ở lại:** sau khi vào, xe đỏ tiếp tục đi trước xe xanh, cùng hướng, ít nhất khoảng 1 s.
4. **Do xe đỏ chủ động:** chính xe đỏ dịch ngang vào; xe xanh giữ làn hoặc đi theo đường cong của làn.

Chen làn trên đường thẳng, nhập làn từ làn bên cạnh sau khi cùng rẽ ở giao lộ, hay nhập dòng từ làn nhập đều là TP, nếu đủ bốn ý trên.

## Xe nhập vào: chia theo hướng chạy trước lúc vào

Quy tắc chốt ngày 2026-11-29, **sau** khi hai lượt gán nhãn đầu đã xong. Cách quy tắc được áp lại cho mẫu hiện có: xem `report/precision_v3.md`.

Xét hướng chạy của xe đỏ **khoảng 2–4 s trước lúc vào** đường đi của xe xanh:

| Xe đỏ trước lúc vào | Nhãn | Ghi chú mẫu |
|---|---|---|
| Cùng chiều, lệch hướng nhỏ (≲ 30°): làn kề, làn nhập, đường dẫn (ví dụ lên cao tốc) | `TP` nếu đủ bốn ý trên | "nhập dòng từ làn nhập vào trước xe xanh" |
| Từ đường ngang, đường nhánh vuông góc, hoặc ngược chiều rồi rẽ vào trước xe xanh (lệch ≳ 45°) | `FP` | "rẽ vào từ đường ngang, không phải chen làn" |
| Hai xe từ hai hướng cùng rẽ vào một đường, xe xanh rẽ vào sau | `FP` | "xe xanh tự rẽ vào sau xe đỏ" |

- Dòng thứ ba áp dụng theo tình huống, không cần đo góc.
- Khoảng 30° đến 45° quy tắc chưa quy định.
- Hình vẽ theo hướng của xe xanh giữa cửa sổ event, nên so hướng xe đỏ với hướng đường nó nhập vào, không chỉ với trục ngang của hình.
- Nếu log bắt đầu khi xe đỏ đang rẽ dở, góc đo được nhỏ hơn thực tế. Xem trên bản đồ xe đỏ đi ra từ đường nào, và ghi điều đó vào `label_note`.

## FP thường gặp

- Xe đỏ **đã ở trong làn của xe xanh từ đầu**; vệt dịch ngang chỉ là nhiễu track hoặc do đường cong.
- **Xe xanh tự đổi làn** sang làn của xe đỏ, hoặc tự rẽ vào sau xe đỏ.
- Xe đỏ **rẽ vào từ đường ngang, đường nhánh vuông góc hoặc từ ngược chiều** (xem mục chia theo hướng chạy).
- Xe đỏ **cắt ngang qua** (giao lộ, quay đầu) rồi đi tiếp sang phía bên kia, không ở lại phía trước.
- Xe đỏ **vào rồi ra lại** cùng phía trong chưa tới 1 s.
- Xe đỏ ở **quá xa** phía trước: khoảng hở cản–cản trên khoảng 3 s (xem ý 2).
- Hai xe **đi song song ở hai làn kề** suốt cửa sổ, không xe nào vào làn xe kia.
- Track rõ ràng hỏng: nhảy vị trí, tốc độ vọt vô lý, xe gần như đứng yên.


---

# 2. Hard braking (phanh gấp)

## Đọc hình (hard braking)

- **Ô trái:** quỹ đạo nhìn từ trên xuống quanh **xe phanh (xanh)**, trục x là hướng xe lúc giữa event; làn xám, xe khác xám đậm, số là giây, đoạn tô đậm là cửa sổ event.
- **Ô giữa:** tốc độ xe phanh. Nét mảnh = vận tốc AV2 ghi trong log; nét chấm = tốc độ tính từ vị trí. Vùng cam = cửa sổ event.
- **Ô phải:** gia tốc trung bình trong 1 s tính từ vận tốc AV2 (m/s²); vạch đỏ đứt là −3 m/s².

## Định nghĩa (TP)

1. Xe **thật sự giảm tốc mạnh**: tốc độ giảm rõ ở cả nét mảnh lẫn nét chấm, gia tốc khoảng −3 m/s² hoặc mạnh hơn, kéo dài ít nhất khoảng 0,5 s.
2. Xe đang chạy (khoảng ≥ 5 m/s) lúc bắt đầu phanh.
3. Quỹ đạo hợp lý: không nhảy vị trí, tốc độ không vọt lên xuống vô lý.

Phanh để dừng đèn đỏ / nhường đường với mức giảm tốc trên vẫn là TP (không cần có va chạm hay xe khác).

## FP thường gặp

- **Nhiễu track**: tốc độ có gai nhọn (vọt lên rồi rơi), hai nét tốc độ không khớp nhau, chỉ một nét giảm.
- Giảm tốc **nhẹ** (gia tốc không chạm khoảng −3 m/s²) hoặc chỉ chạm thoáng qua.
- Xe gần như đứng yên, dao động quanh 0–2 m/s.
- Vị trí nhảy (track đổi ID / bị gộp).

---

# 3. Pedestrian crossing (người đi bộ băng qua đường)

## Đọc hình (pedestrian)

- **Ô trái:** nhìn từ trên xuống quanh **người đi bộ (đỏ)**, trục x là hướng bắc của bản đồ (không xoay). Làn xám, **vạch qua đường tô vàng**, xe khác xám, xe ghi log (AV) xanh. Số là giây, đoạn tô đậm là cửa sổ event.
- **Ô phải:** tốc độ người đi bộ (m/s); vùng cam là cửa sổ event.

## Định nghĩa (TP)

1. Người đi bộ **băng qua phần đường xe chạy**: đi trên vạch qua đường (vàng), hoặc đi cắt ngang qua làn xe (không đi dọc theo làn).
2. Đang đi thật: tốc độ khoảng 0,5–3 m/s, quãng dịch chuyển trong cửa sổ ít nhất khoảng 2 m.

Không cần có xe đang tới hay xung đột với xe nào; chỉ cần đúng là đang băng qua đường.

## FP thường gặp

- Đi **dọc vỉa hè / dọc theo làn**, không băng qua.
- **Đứng yên** hoặc rung tại chỗ (nhiễu), dịch chuyển rất nhỏ.
- Đi trong bãi đỗ xe / khu không có làn xe chạy.
- Thực ra là người đi xe đạp / chạy nhanh (tốc độ > 3 m/s kéo dài), hoặc track nhảy.

---

## Khi phân vân

Ghi `?` và nêu lý do trong `label_note`. Người kiểm sẽ xem lại các dòng `?` và một phần dòng `TP`/`FP`.
