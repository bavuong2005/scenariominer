# Kết quả triển khai CARLA nền và validators

Ngày 2026-11-30. Nhánh mai-le-ba-vuong. Thay đổi giữ trong working tree theo yêu cầu.

## Phần đã nối vào hệ thống

- Worker CARLA chạy dispatcher định kỳ 5 giây. Scenario đã commit trong Run thật succeeded là nguồn yêu cầu bền vững. Chỉ XML valid, esmini passed, không dirty, đủ XOSC/OpenDRIVE/logical/reference mới được tạo job tự động.
- Scenario draft cũng được hậu kiểm. Mở tab hoặc GET không tạo job. POST từ người dùng nâng priority của job queued cùng fingerprint. Job đang thực thi tiếp tục đến cuối.
- Dispatcher giữ PostgreSQL advisory lock trong suốt lượt thực thi. Endpoint giữ owner trong DB. Khởi động lại mà còn owner chưa kết thúc thì chuyển recovery. Hạn mức mặc định ba lượt interactive liên tiếp rồi chọn nền nếu còn nền, cấu hình CARLA_INTERACTIVE_QUOTA.
- Fingerprint gồm dữ liệu đầu vào, reference, mã adapter/capture và controller. Mỗi lượt sao chép input vào thư mục inputs riêng. Các lần chạy khác nhau giữ thư mục/job riêng. Rescore dùng snapshot/reference của lượt đó, thêm kết quả cũ vào physics_history.
- CARLA quay ba camera cùng telemetry bằng runner hiện hữu. Lỗi render/encode vẫn thử chấm telemetry. Lỗi validator giữ video. media_status riêng với physics_result.
- V1 kiểm miền hữu hạn, thứ tự cận, giới hạn đi bộ, miền phanh và miền đổi làn có nghiệm theo mô hình đang dùng. V2 kiểm phanh, gia tốc ngang cực đại của đổi làn sinusoidal, dấu/thời gian/profile. Kiểm dùng trong generator, biến thể, sửa khoảng và validate lại ở các điểm tương ứng.
- Người đi bộ hiện đi từ t=0 theo profile. V2 giữ quy ước này khi kiểm cửa sổ, không dùng t_event như lệnh bắt đầu chuyển động.
- physics_limits.json phiên bản 1.1.0-trial dùng 1.5 m/s và 0.5 giây vượt liên tục. Một đỉnh ngắn giữ ở max error. Khoảng mất mẫu cắt chuỗi. Chấm trước khi làm tròn; value có dấu giữ tương thích CLI, UI dùng độ lớn.
- API tiến độ CARLA trả số đủ điều kiện, bỏ qua kèm lý do, chờ, chạy, hoàn tất, video ready và kết quả validation. UI Nạp log đọc mỗi 5 giây. Hàng duyệt có nút ưu tiên ca đang chờ, cảnh báo tracking đọc được, panel bằng chứng và các điều khiển video hiện hữu.

## Kiểm chứng thực tế

- Baseline trước sửa dispatcher/V1/V2: 46 test physics/review đạt.
- Regression cuối toàn bộ apps/api/tests đạt 150 test, Ruff đạt. Có bốn warning hiện hữu về asyncio_mode và FastAPI/httpx deprecated.
- Production frontend đã build thành công, gồm TypeScript và lint.
- Đã build/cập nhật stack bằng docker compose --profile carla up --build -d. PostgreSQL volume cũ có cột mới và bảng carla_endpoints, worker dispatcher khởi động.
- Run AV2 thật RUN-1045D86A, id 3a226305-b6e0-4b45-b9dc-a7c69cdfe6ac: một scene, bốn event/scenario, Run succeeded, bốn ca eligible và queued. Chưa có video mới từ Run này.
- POST hai lần trên ca hàng duyệt thật trả cùng job efa09318-dc13-4c52-944a-fadea313ad34, priority=1, status=queued.
- Các test điều phối dùng SQLite fixture cho barrier, dedup, nâng priority, fairness và rescore history. Chưa đo concurrency/kill-worker trên PostgreSQL với CARLA đang thực thi.
- /health/services trả worker responding, CARLA unavailable. Probe trực tiếp trong carla-worker cũng unavailable. Chưa xác nhận cảm biến khởi tạo, độ phủ telemetry và ba video mới trên simulator thật.
- Dispatcher tự xét cả Run thật cũ đủ điều kiện khi khởi động. Những ca đó cũng xuất hiện trong hàng đợi. Các attempt có fingerprint cũ không được tính là video mới của revision/config hiện tại.

## Cách thử

1. Khởi động CARLA 0.9.16 tại endpoint server được cấu hình. Kiểm /health/services có CARLA connected.
2. Chạy docker compose --profile carla up --build -d.
3. Nạp một Run AV2 thật. Chờ esmini hoàn tất, xem bộ đếm CARLA bên dưới tiến độ Run.
4. Vào Hàng duyệt. Nếu video chưa xong, bấm ưu tiên ca đó. Khi có kết quả, mở ba góc và panel kiểm chứng.
5. Đổi ngưỡng rồi triển khai lại backend trước khi rescore. POST /api/v1/scenarios/{scenario_id}/review-simulations/{job_id}/rescore chấm snapshot cũ và giữ lịch sử. Legacy thiếu snapshot trả 409 để tránh ghép sai reference.

Nếu endpoint đang recovery, người vận hành phải dừng runner cũ và khởi động lại CARLA trước. Sau khi xác nhận điều đó, chạy:

```powershell
docker compose exec carla-worker python -m scenariominer.carla_dispatch --confirm-server-restarted-and-runners-stopped
```

Lệnh từ chối nếu còn worker giữ advisory lock. Không dùng nó để cưỡng đoạt world đang chạy.

## Mục của plan còn chưa hoàn thành hoặc chưa xác nhận

- Chưa nghiệm thu CARLA thật, ba loại tình huống, thứ tự 50 → 100 → 51 trong simulator, kill-worker, world cleanup và chất lượng video. CARLA hiện chưa kết nối được.
- Chưa rà trực quan ba viewport và bàn phím trên bản UI mới. Build thành công chưa chứng minh đầy đủ tương tác.
- Chưa có benchmark GPU/thời gian/dung lượng, chưa hiệu chỉnh ngưỡng theo nhãn reviewer. Các con số tracking vẫn là thử nghiệm.
- Chưa có kho ValidationResult bất biến cho mọi lần V1/V2 và thống kê báo cáo trước/sau từng validator. Hiện ca gốc lỗi trước generate giữ failure_reason, rescore V3 giữ lịch sử theo job.
- UI chưa có lỗi gắn riêng từng trường cho mọi V1/V2. Backend trả lỗi xác thực; form hiện tiếp nhận thông báo theo cơ chế sẵn có.
- Chưa có hệ thống giữ frame bền vững để retry riêng encode sau restart. Hiện retry job lỗi tạo attempt chạy lại toàn bộ, telemetry của attempt lỗi vẫn được giữ nếu đã ghi được.
- Chưa có API cancel, tự phục hồi world bằng cách restart server, hoặc lease heartbeat/fencing token theo toàn bộ thiết kế trong plan. Bản hiện tại dùng session advisory lock và endpoint recovery để tránh cấp lại world khi owner mất.
- Chưa chặn script CARLA thủ công ngoài app dùng chung endpoint. Khi thử script riêng, cần endpoint riêng để giữ giả định một chủ sở hữu.
- Chưa xác minh ánh xạ thời gian video–telemetry, nên chưa bật tua tới vi phạm.

Các mục trên còn nằm trong phạm vi kế hoạch tổng. Không coi lượt triển khai này là đã nghiệm thu toàn bộ P0–P6.
