# Các vấn đề còn mở

Cập nhật 2026-12-10, detector 4.4.0 (bản đầu 2026-11-30, detector 3.0.0). Danh sách tổng hợp từ lượt rà kiểm tra vật lý, detector và mục "Chưa làm" trong `CLAUDE.md`. Đây là danh sách vấn đề, chưa phải kế hoạch và chưa có quyết định của nhóm.

Đã sửa trong PR #24, không nhắc lại ở đây:

- Biến thể không lưu kết quả kiểm tra vật lý.
- Thiếu dữ liệu vẫn ra `passed`.
- `CLAUDE.md` và `AGENTS.md` ghi detector v2 và `wrong_way`.

Đã xong sau đó:

- Kịch bản gốc dựng trên bản đồ AV2, bám log (R55).
- Không còn tạo ego minh họa cho event mới (R54).
- Telemetry CARLA trong job review, cột `ReviewSimulation.physics_result` (trước là B2).
- Kiểm tra tham số trước khi sinh, V1/V2 (trước là B6).
- Đăng nhập thật, thay demo token (trước là D2).

## A. Hình học đường và tái hiện kịch bản

### A1. Biến thể và CARLA Town05 vẫn dùng đường thẳng

- Kịch bản gốc của Run thật đã theo bản đồ AV2 (R55). Scenario của Run cũ vẫn là đường thẳng.
- Biến thể sinh từ ca cong hoặc giao lộ bị dựng lại trên đường thẳng, nên thành tình huống khác với ca gốc.
- Bản CARLA Town05 và bản CARLA trong ZIP dựng lại trên đường thẳng. Chế độ CARLA OpenDRIVE theo bản đồ thật, nhưng benchmark 4.2.0 chỉ chạy được 9/20 ca.

### A2. RMSE ở ca đường cong bị méo do cách đo (chưa kiểm lại sau R55)

Ghi nhận ở 3.0.0: khung tọa độ của ego lúc t = 0 không xoay theo ego, nên khi ego rẽ thì lệch ngang tăng dần dù hai xe chỉ đi theo làn. Cần kiểm lại trên kịch bản c2.

### A3. Ego minh họa chỉ còn ở Run cũ

Từ detector 4.0.0, ego luôn là xe có thật trong log. Kịch bản của Run cũ có tag `ego_tong_hop` vẫn mang giả định cũ.

### A4. Thời gian đổi làn mặc định

- Cut-in có dịch ngang ≤ 0,5 m dùng `lc_duration` mặc định 3 s, không phải số đo.
- Các ca này có cờ `lc_duration_defaulted`.

## B. Kiểm tra vật lý và CARLA

### B1. Chưa kiểm tra CARLA cho mọi kịch bản

- Town05 preflight (R50) là tùy chọn, mặc định tắt. Preflight đạt chỉ cho biết kịch bản khởi tạo và chạy hết, không cho biết độ khớp.
- `oncoming_intrusion` chưa có bản CARLA (R59).

### B3. Panel vật lý dưới video CARLA không ghi nguồn (ghi nhận 2026-11-30, chưa kiểm lại)

Panel này hiện kết quả của esmini, nhưng không ghi nguồn. Reviewer dễ hiểu đó là phép đo của video CARLA.

### B4. Ngưỡng chưa hiệu chỉnh

- Các ngưỡng trong `physics_limits.json` chưa được hiệu chỉnh trên tập ca đã kiểm tay.
- Riêng ngưỡng tracking CARLA (1,5 m/s) cũng chưa được hiệu chỉnh.
- Vì vậy kiểm tra vật lý chưa đủ tin cậy để thành lớp lọc.

### B5. Lỗi do phía CARLA làm nhiễu kết quả

Các lỗi đã biết:

- Job người đi bộ hỏng ("Unable to add actors") khi điểm xuất phát nằm ngoài vỉa hè Town05.
- Điểm xuất phát trên Town05 lệch.
- Ego bò chậm sau khi dừng: PID đạp ga ở số 0 rồi vọt lên 2,7 m/s.
- ScenarioRunner đặt vận tốc khởi tạo dạng bậc, và `PedestrianControl` gần như là động học.
- Kết quả phụ thuộc mẫu xe và controller (A2 + hệ truyền động Tesla, R40).

Vì vậy, CARLA lệch so với esmini chưa đủ để kết luận kịch bản vô lý.

## C. Detector và đánh giá

### C1. Chưa đo precision của detector 4.x

- Số 0,487 (cut-in), 0,903 (phanh gấp), 0,938 (người đi bộ) là của 3.0.0, không áp dụng cho 4.4.0.
- `oncoming_intrusion` và `cut_out` có rất ít event (4 và 9 trên 8 264 scene ở 4.1.0), chưa đủ để kết luận.

### C2. Chưa có nhãn cho detector 4.4.0

- Nhãn v3: 480/567 dòng chỉ có AI gán, chưa đủ R23a và không dùng được cho 4.x.
- Bảng `Label` chưa có trong DB; tab Báo cáo chưa nối precision theo mẫu.

### C3. Recall chưa đo

- Cả năm loại đều chưa đo recall.
- Cần gộp ứng viên từ detector chặt và nới lỏng, cùng các scene ngẫu nhiên được xem toàn bộ.

### C4. Golden test không còn so cut-in

- Từ 3.0.0, golden JSON chỉ so hard braking và pedestrian.
- Cut-in chỉ còn `test_fixture_cut_in_v3`, kiểm một event, và khung thời gian cho phép dao động rộng.

## D. Hệ thống và hồ sơ

- **D1.** Chưa có heartbeat/recovery cho Run kẹt `running` (R33).
- **D3.** Dataset `custom` bị từ chối (`DATASET_ACCESS_DENIED`) vì chưa có `DatasetRegistration`. R7 lệch với code.
- **D4.** `MOCK_PIPELINE` mặc định `true`: clone mới chạy `docker compose up` ra dữ liệu mock.
- **D5.** `WORKLOG.md`, `JOURNAL.md`, `PROJECT_CONTEXT.md` vẫn là template chưa điền. Thiếu journal/worklog từng làm một đội mất điểm rubric (`docs/guide/chapter-14.md`, case 8).
