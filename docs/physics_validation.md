# Kiểm tra phù hợp vật lý (validator lớp 3): hiện trạng và việc cần làm

Cập nhật 2026-11-28. Tài liệu này mô tả phần đã có và phần còn thiếu để kiểm tra vật lý trở thành một lớp lọc kịch bản trong pipeline. Hành vi chuẩn vẫn ở `rules.md` (R14a, R19a, R21, R40–R42). Khi đổi hành vi, sửa `rules.md` trước, theo thứ tự trong `CLAUDE.md`.

## 1. Hai câu hỏi cần trả lời

| Câu hỏi | Simulator | Vì sao |
|---|---|---|
| Kịch bản có ra lệnh điều vô lý không? (tốc độ nhảy bậc, gia tốc quá mức, va chạm lúc khởi tạo...) | esmini | esmini không có physics engine, thực thi `.xosc` đúng từng chữ. Lệnh vô lý trong kịch bản hiện nguyên trên quỹ đạo. |
| Xe có động lực học thật có thực hiện được kịch bản không? | CARLA | CARLA có lốp, khối lượng, phanh, hộp số, bộ điều khiển PID. Lệnh vượt khả năng xe thì CARLA không làm theo được, và độ lệch so với esmini cho thấy điều đó. |

Cả hai dùng chung một bộ luật và một file ngưỡng. Kiểm tra trên CARLA có thêm cảm biến va chạm và độ lệch so với esmini.

## 2. Vị trí trong pipeline hiện tại

```text
Run (worker):  detect → logical ──(lớp 1: lọc gia tốc vô lý, cut-in thiếu thời gian đổi làn)──→ .xosc
                 → esmini → check_trajectory (lớp 3 trên esmini, chỉ cảnh báo) → DB + UI
Chạy thử lại:  esmini → check_trajectory (như trên)
Hàng duyệt:    job CARLA (Town05) → chỉ quay video.mp4, KHÔNG kiểm tra vật lý
Ngoài app:     scripts/carla_physics/ → ScenarioRunner + control_logger → check_carla (lớp 3 trên CARLA)
```

- Không có bước kiểm tra nào trước esmini. Lớp 2 (ràng buộc tổ hợp tham số của Concrete Scenario) chưa có, vì app chưa sinh biến thể.
- Kết quả trên esmini là **cảnh báo**: không đổi `sim_status`, không chặn gửi duyệt (R14a).
- Kịch bản không tự được đưa sang CARLA. CARLA chỉ chạy khi người duyệt chọn ở Hàng duyệt, và job đó không ghi gì vào Scenario (R19a).

## 3. Đã có

### 3.1. Thành phần

| File | Vai trò |
|---|---|
| `apps/api/scenariominer/pipeline_core/physics_limits.json` | Ngưỡng có phiên bản (`version` 1.0.0), kèm nguồn của từng ngưỡng. |
| `apps/api/scenariominer/pipeline_core/physics_check.py` | `check_trajectory` (quỹ đạo esmini), `carla_csv_to_trajectory` + `check_carla` + `tracking_errors` (quỹ đạo CARLA), CLI `trajectory` và `carla`. |
| `apps/api/scenariominer/pipeline_core/generate.py` | Gọi `check_trajectory` sau mỗi lần esmini chạy; kết quả vào `physics_status` / `physics_checks` của Scenario. |
| `apps/web/app/WorkspaceScreens.tsx` | Khung "Kiểm tra vật lý" ở tab Kịch bản và Hàng duyệt. |
| `apps/api/tests/test_physics_check.py` | Test các luật, cả phần đọc CSV CARLA. |
| `apps/api/scenariominer/pipeline_core/carla_assets/scenariominer_vehicle_control.py` | Controller xe CARLA (R40): phanh tối đa 1,0, bám `speed_profile`, hệ truyền động một cấp. |
| `scripts/carla_physics/` | Bộ công cụ chạy kiểm tra trên CARLA bằng tay, xem mục 4. |

### 3.2. Luật và ngưỡng

Gia tốc và jerk tính từ vị trí đã làm mượt Savitzky-Golay (cửa sổ 0,5 s, bậc 2). Bước nhảy xét trên dữ liệu thô. Không dùng `get_velocity()` của CARLA cho gia tốc, vì giá trị đó dao động theo từng tick.

| Mã | Áp cho | Ngưỡng | Ghi chú |
|---|---|---|---|
| `INIT_OVERLAP`, `COLLISION` | Ego + Actor | hộp bao có hướng chồng nhau | Xe 4,5 × 1,8 m, người đi bộ 0,6 m (giả định của generator; AV2 không có kích thước). |
| `SPEED_JUMP` | mọi actor | \|Δv\|/Δt > 15 m/s² trong một tick | Dấu hiệu tốc độ bị đặt thẳng. |
| `POSITION_JUMP` | mọi actor | quãng một tick > 1,5 × v·Δt + 0,5 m | Dịch chuyển tức thời. |
| `ACCEL_EXCEEDED`, `DECEL_EXCEEDED` | xe | 5 / 8 m/s² | Cùng khoảng hợp lý của detector. |
| `FRICTION_EXCEEDED` | xe | √(a_dọc² + a_ngang²) > 0,8 g | Vòng tròn ma sát, đường nhựa khô. |
| `JERK_EXCEEDED` | xe | 20 m/s³ | Trần cho phanh hoặc tăng tốc khẩn cấp. |
| `PED_SPEED_EXCEEDED`, `PED_ACCEL_EXCEEDED` | người đi bộ | 3 m/s, 3 m/s² | Tốc độ trùng `PED_MAX_SPEED` của detector. |
| `COLLISION_SENSOR` | chỉ CARLA | cảm biến va chạm của CARLA | Va chạm theo lưới 3D thật. |
| `TRACKING_ERROR` | chỉ CARLA | tốc độ lệch esmini > 1,5 m/s | Xe không làm được điều kịch bản yêu cầu. Mới so tốc độ, chưa so vị trí. |

Việc ScenarioRunner đặt vận tốc khởi tạo cho xe vừa spawn là điều kiện ban đầu. Nó được ghi `init_velocity_set` và không bị tính là `SPEED_JUMP`. Mốc t = 0 của CARLA là tick actor cuối cùng nhận vận tốc khởi tạo.

### 3.3. Những sửa đã làm nhờ kiểm tra vật lý

- **R40, controller CARLA:** phanh tối đa 0,3 không đủ cho ca phanh gấp; ScenarioRunner bỏ qua chuyển tốc độ tuyến tính. Controller nâng phanh lên 1,0 và bám `speed_profile`.
- **R40, mẫu xe:** Tesla Model 3 bó phanh dưới khoảng 5 m/s (−27 m/s² trong vài tick). Chuyển sang Audi A2 kèm hệ truyền động một cấp của Tesla. Ca TC03 trước va chạm: RMS tốc độ xe trước giảm từ 0,70 xuống 0,28 m/s.
- **R41, generator người đi bộ:** người đi bộ đứng yên rồi nhảy bậc 0 → `ped_v` được thay bằng chuyển động từ t = 0 theo `actor_profile`. `SPEED_JUMP` của người đi bộ giảm từ 494 xuống 0.
- **R42, đường đi người đi bộ:** đi theo đường log, góc gấp được bo tròn. Ca có ego thật: RMSE dọc/ngang giảm từ 3,30/2,50 m xuống 0,61/0,42 m.

### 3.4. Số đo hiện có

- **esmini, 546 quỹ đạo đã lưu** (generator cũ, trước R41), đo bằng `esmini_batch_check.py`: cut-in 11/11 đạt; phanh gấp 8/37 cảnh báo (đều là va chạm, 24/37 ca ego minh họa); người đi bộ 496/498 cảnh báo, chủ yếu `SPEED_JUMP` do generator cũ.
- **esmini, 496 quỹ đạo người đi bộ sinh lại bằng generator 2.2.0:** 68 cảnh báo; 44 va chạm (36 ở ca ego minh họa); 16 `PED_SPEED_EXCEEDED` do log có lúc nhanh hơn 3 m/s; 4 `PED_ACCEL_EXCEEDED`.
- **CARLA, đo từng ca trên đường thẳng**, RMS lệch tốc độ so với esmini:

| Ca | Ego | Actor |
|---|---|---|
| TC03, phanh gấp | 0,38 m/s | 0,28 m/s |
| Cut-in | 0,41 m/s | 0,46 m/s |
| Phanh gấp `001b6b4c` | 0,51 m/s | 0,43 m/s |
| Người đi bộ `177e17b2` | 0,60 m/s | 0,15 m/s |

  Ở ca người đi bộ `177e17b2`, walker lệch đường đi của esmini RMS 0,27 m.

## 4. Chạy kiểm tra CARLA bằng tay

Cần server CARLA 0.9.16 trên host. Chạy `-nullrhi` là đủ cho kiểm tra; quay video thì cần bật kết xuất. Các bước chạy trong container `carla-worker` (`docker compose --profile carla up`), sau khi chép `scripts/carla_physics/` vào container.

```sh
docker cp scripts/carla_physics p-055-carla-worker-1:/tmp/carla_physics
docker exec -it -w /tmp/carla_physics p-055-carla-worker-1 sh

# Đầu vào: bản esmini của scenario (esmini/{code}.xosc trong ZIP, hoặc scenarios/<id>/scenario.xosc
# trong storage), straight_road.xodr nằm cạnh nó.
python -B prepare_case.py /var/lib/scenariominer/artifacts/scenarios/<id>/scenario.xosc /tmp/cases/<tên>   # thêm --town05 nếu muốn Town05
sh run_case.sh /tmp/cases/<tên>
python -B compare_case.py /tmp/cases/<tên> --json /tmp/cases/<tên>/result.json
```

| Script | Việc |
|---|---|
| `prepare_case.py` | Chạy esmini lấy `reference.json`; tạo `carla.xosc` bằng `compile_carla_xosc` (như job hàng duyệt); chép controller; kiểm XSD. |
| `run_case.sh` | Chạy ScenarioRunner song song với `control_logger.py`; ra `control_log.csv`, `sr.out`, `logger.out`. |
| `control_logger.py` | Client CARLA thứ hai, ghi mỗi tick: vị trí, hướng, tốc độ, gia tốc, lệnh ga/phanh/lái/số, lệnh người đi bộ, va chạm. |
| `compare_case.py` | `check_carla` + lệch tốc độ + tick giảm tốc < −10 m/s². Trên đường thẳng có thêm lệch vị trí, quãng đi và khoảng cách tới đường esmini. |
| `vehicle_brake_probe.py` | Đo phanh và hệ truyền động của mẫu xe. Chạy lại khi muốn đổi mẫu xe (cơ sở của R40). |
| `esmini_batch_check.py` | Thống kê cảnh báo trên mọi scenario trong storage; `--regenerate` để sinh lại bằng generator hiện tại. Chạy trong container api. |

Lưu ý khi chạy:

- Trên Town05, tọa độ khác bản gốc, nên `compare_case.py` chỉ so tốc độ. Muốn so vị trí thì dùng bản đường thẳng.
- Chạy nhiều lần liên tiếp, server CARLA có thể dừng với lỗi `Assertion failed ... MultiStreamState.h:100`. Khi đó tắt hẳn rồi mở lại server.
- `carla-worker` có `extra_hosts: host.docker.internal:host-gateway` trong `docker-compose.yml`, nên tên `host.docker.internal` dùng được cả trên Docker Linux.

## 5. Lỗi chỉ CARLA bắt được (đã gặp)

| Lỗi | Biểu hiện trong `compare_case.py` | Trạng thái |
|---|---|---|
| Phanh tối đa 0,3 của `LocalPlanner` | `TRACKING_ERROR`: xe trước hãm −1,26 m/s² thay vì −3,12 m/s² | Đã sửa (R40) |
| Tesla bó phanh dưới 5 m/s | `decel_spikes`: −27 m/s² trong 3–4 tick | Đã sửa (R40, Audi A2) |
| Hộp số 5 cấp của A2 về số 1 sau khi được đặt vận tốc | Tốc độ tụt từ 11 xuống 5–6 m/s ngay đầu ca | Đã sửa (R40, hệ truyền động một cấp) |
| PID dao động ở ego cut-in | Ga 0,75 ↔ phanh 0,3, chu kỳ khoảng 0,4 s | Còn, nhỏ |
| **Ego bò chậm sau khi dừng** (ca người đi bộ có ego dừng) | Ego dừng ở 3,1 s khi kịch bản còn muốn 0,9 m/s. PID đạp ga 0,75 suốt 0,5 s mà xe vẫn ở số 0, đứng yên. Vào số 1 thì vọt lên 2,7 m/s rồi phanh hết cỡ. Kết quả: `SPEED_JUMP`, `ACCEL_EXCEEDED`, `JERK_EXCEEDED`, `TRACKING_ERROR` của Ego | **Còn**, cần sửa ở controller |
| Walker xuất phát ngoài mặt đường đi rất chậm (bản đồ đường thẳng) | `TRACKING_ERROR` / lệch quãng đi lớn ở Actor | Còn |
| Walker xuất phát xa vỉa hè Town05 không spawn được | ScenarioRunner báo "Unable to add actors" | Còn |

## 6. Việc cần làm

Thứ tự đề xuất. Mỗi mục đổi hành vi thì sửa `rules.md` trước.

### 6.1. Đưa kiểm tra CARLA vào job hàng duyệt (lớp 3 trên CARLA)

1. Trong `render_carla`, ghi dữ liệu như `control_logger.py`. Job đã là một client CARLA, nên có thể ghi ngay trong `on_tick` mà không cần process thứ hai.
2. Chạy `check_carla` với tham chiếu là `trajectory.json` của esmini; lưu `physics_status` / `physics_checks` vào `ReviewSimulation` (thêm cột, `ensure_schema`). Không đổi `sim_status` và RMSE của Scenario (R19a).
3. Video quay trên Town05 nên chỉ so tốc độ được. Cần chốt: thêm một lần chạy không kết xuất trên đường thẳng để so vị trí, hoặc chỉ so tốc độ.
4. Hiện kết quả ở Hàng duyệt cạnh video CARLA, để người duyệt biết video có diễn đúng kịch bản không.

### 6.2. Hoàn thiện luật cho CARLA

1. `TRACKING_ERROR` hiện chỉ so tốc độ. Cần thêm lệch quãng đi và vị trí trên đường thẳng; phần tính toán đã có trong `compare_case.py`, chỉ cần chuyển vào `physics_check.py` kèm test.
2. Ngưỡng riêng cho CARLA (`carla_tracking_speed_error` 1,5 m/s mới là ước lượng). Hiệu chỉnh bằng một lần chạy CARLA hàng loạt (mục 6.4).
3. Sửa lỗi ego bò chậm sau khi dừng: giới hạn tích phân PID hoặc giữ phanh khi tốc độ đích dưới khoảng 0,5 m/s và xe đã dừng. Sau đó đo lại bằng `compare_case.py`.

### 6.3. Từ cảnh báo thành lọc (validator lớp 3)

1. **Chia mức nghiêm trọng theo mã** trong `physics_limits.json`:
   - **Loại:** lỗi không thể có ngoài đời thật, tức lỗi của generator hoặc simulator: `INIT_OVERLAP`, `POSITION_JUMP`, `SPEED_JUMP`.
   - **Cảnh báo:** các mã còn lại. `COLLISION` thường là chính tình huống đáng giá (phanh gấp, người đi bộ) nên không được loại tự động. Ở ca ego minh họa, va chạm là do cách dựng.
2. Sửa R14a: `physics_status` thêm giá trị `rejected`; kịch bản bị loại không gửi duyệt được nhưng vẫn giữ artifact, và engineer chạy lại được sau khi sửa khoảng tham số.
3. Bảng `ValidationResult` (`event_id` / `scenario_id`, `layer`, `validator` + phiên bản, `status`, `checks` JSON) dùng chung cho lớp 1, 2, 3.
4. Lưu event bị lọc ở lớp 1. Hiện `RealPipeline.run` chỉ đếm (`dropped += 1`) rồi bỏ, không lưu chi tiết.

### 6.4. Đo hàng loạt trên CARLA

Viết vòng lặp dùng `prepare_case.py` → `run_case.sh` → `compare_case.py` cho toàn bộ scenario trong storage (khoảng 0,3 s/ca với esmini; CARLA chậm hơn nhiều, nên chạy `-nullrhi`). Dùng để:

- hiệu chỉnh ngưỡng `TRACKING_ERROR`;
- báo tỉ lệ kịch bản chạy được trên CARLA theo loại tình huống (brief 10.3, chưa đặt mục tiêu số);
- đếm số ca lỗi spawn người đi bộ trên Town05.

### 6.5. Giao diện và báo cáo

1. Tab danh sách kịch bản bị loại hoặc bị cảnh báo: lọc theo lớp, loại tình huống, mã lỗi.
2. Bấm vào một ca: mở phát lại 2D (`SimReplay`) tại thời điểm `t` của lỗi, đánh dấu actor và khoảng vi phạm trên thanh thời gian.
3. Tab Báo cáo: số kịch bản trước và sau từng lớp (brief 10.2), số cảnh báo theo mã.

### 6.6. Để sau

- Lớp 2: kiểm tra ràng buộc tổ hợp tham số trước khi sinh `.xosc`, khi app có quét tham số.
- Kiểm tra CARLA trong Run (R2 hiện chỉ cho phép esmini).

## 7. Quyết định cần nhóm chốt

1. Danh sách mã thuộc mức "loại" (đề xuất ở 6.3).
2. Kiểm tra CARLA có chặn đưa vào thư viện không, hay chỉ là bằng chứng cho người duyệt.
3. Mốc so sánh của CARLA: đường thẳng (so được vị trí) hay Town05 (giống video).
4. Ngưỡng `TRACKING_ERROR` sau khi có số đo hàng loạt.
