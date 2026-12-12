# Mô hình dữ liệu

ZIP giữ nguyên cấu trúc log, tối đa 10.000 mục trong thư mục log; bộ đệm ZIP nằm trong tệp tạm, không lưu thành artifact lâu dài.

PostgreSQL. Trường lồng nhau dùng JSONB. Khóa chính là UUID. Mã hiện trên màn (`EVT-001`, `SCN-AV2-0108`) là `code`, duy nhất trong một Run.

Nguồn của một số:

| Nguồn | Nghĩa | Sửa trên UI |
|---|---|---|
| `observed` | Đo từ log | Không |
| `computed` | Tính từ quỹ đạo đã chuẩn hóa | Không |
| `suggested` | Khoảng min/max do pipeline đề xuất | Có, và khi sửa thì nguồn khoảng thành `edited` |
| `edited` | Kỹ sư đã đổi min hoặc max | Có |

## Tài khoản và phiên đăng nhập

Không có tự đăng ký. Ba tài khoản bootstrap (`admin`, `engineer`, `reviewer`) được API tạo từ cấu hình triển khai; mật khẩu băm bằng scrypt trước khi ghi DB. Backend chỉ lưu hash của session token ngẫu nhiên, không lưu token thô. Cookie phiên HttpOnly, SameSite=Lax, Secure trên deployment HTTPS; phiên hết hạn sau 12 giờ hoặc bị thu hồi khi đăng xuất.

Bootstrap dùng unique `username` để chèn không trùng và khóa dòng tài khoản trước khi kiểm tra/cập nhật mật khẩu. Mỗi lần bootstrap cập nhật tài khoản và thu hồi phiên trong cùng một transaction; không đổi ID/hash hoặc thu hồi phiên nếu mật khẩu giữ nguyên. Không thêm bảng hay cột.

### AuthUser

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | ID ổn định dùng làm actor/created_by |
| `username` | text, unique | Tên đăng nhập chuẩn hóa chữ thường |
| `display_name` | text | Tên hiển thị |
| `role` | enum | `admin` \| `engineer` \| `reviewer` |
| `password_hash` | text | Scrypt hash gồm salt và tham số; không trả qua API |
| `is_active` | bool | Tài khoản bị vô hiệu hóa không thể đăng nhập hoặc dùng session |
| `created_at` | timestamptz | |

### AuthSession

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `user_id` | uuid | FK tới `AuthUser` |
| `token_hash` | text, unique | SHA-256 của token ngẫu nhiên trong cookie |
| `created_at` | timestamptz | |
| `expires_at` | timestamptz | 12 giờ từ lúc đăng nhập |
| `revoked_at` | timestamptz, null | Được đặt khi đăng xuất đúng phiên của người dùng đã xác thực, hoặc khi đổi mật khẩu bootstrap; không ghi đè thời điểm đã thu hồi |

## Nguồn dataset nội bộ

UI cho phép chọn **Dataset nội bộ (đường dẫn)** và nhập thư mục scenario. API nhận path tương đối dưới `INTERNAL_DATA_ROOT`, hoặc path tuyệt đối chỉ khi resolve bên trong root này. Backend đối chiếu dataset đăng ký, quyền của `created_by`, license/ủy quyền và `pii_anonymized = true` trước khi đọc scene. Chỉ ghi path tương đối đã chuẩn hóa hoặc `dataset_source_ref`; không serialize absolute path.

### DatasetRegistration

Nguồn nội bộ phải được đăng ký trước; đây là metadata quản trị, không phải field người dùng tự khai trên form.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `source_ref` | text | ID ổn định của nguồn nội bộ |
| `root_relative_path` | text | Đường dẫn đã chuẩn hóa bên trong `INTERNAL_DATA_ROOT` |
| `license_ref` | text | Tham chiếu license/ủy quyền |
| `pii_anonymized` | bool | Chỉ `true` mới cho phép xử lý |
| `allowed_users`, `allowed_groups` | uuid[] / text[] | User/group có quyền đọc |
| `enabled` | bool | Có thể tắt nguồn mà không xóa lịch sử |

## Run

Một lần bấm **Chạy pipeline**.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `name` | text | Tên lần chạy do kỹ sư nhập, ví dụ `AV2 validation run 01` |
| `code` | text | Mã Run hiển thị trong lịch sử |
| `dataset` | `av2_val` \| `av2_train` \| `custom` | HTML cho phép dataset nội bộ qua đường dẫn. |
| `dataset_path` | text, null | Input API; bắt buộc với `custom`. Với AV2 để trống dùng split cấu hình sẵn, hoặc nhập path trong AV2 root cấu hình. Không lưu/trả absolute path. |
| `max_scenes` | int | Số scene/log đọc. Mặc định 50; không có trần cứng |
| `event_types` | text[] | Tập con của năm loại ở bảng Event (`event_type`): `cut_in`, `hard_braking`, `pedestrian_crossing`, `oncoming_intrusion`, `cut_out` |
| `simulator` | `esmini` | Cố định trong MVP; HTML không có lựa chọn simulator. |
| `detector_baseline` | `rule` \| `rule_ml` | `rule`: luật 4.4.0. `rule_ml`: luật nới lỏng tìm ca nghi ngờ, model ML quyết định (R1a). Run trước 2026-12-11 có `rule_ml` là luật 4.4.0 rồi lọc bằng model. |
| `ml_rejected_count` | int, null | `rule_ml`: số ca nghi ngờ model loại. Null với `rule`. |
| `town05_status` | text, null | `preflight_checking`, `preflight_passed`, `preflight_failed`; null với mock/Run cũ. `checking`/`passed`/`failed` giữ nghĩa của các Run render cũ. `preflight_passed` không có nghĩa là đã tạo video. |
| `town05_candidate_count`, `town05_checked_count` | int, null | Tổng ứng viên và số đã preflight (kể cả bị loại vì thiếu input); null với Run cũ. |
| `geometry_rejected_count` | int, null | R55: số event bị bỏ vì bản c2 (bản đồ AV2) dựng lỗi hoặc esmini chạy không đạt; lý do từng ca ở `runs/<id>/geometry_rejected.json`. Null với Run trước R55. |
| `town05_filtered_count` | int, null | Số event thật bị loại trước khi tạo Scenario vì không qua Town05 preflight; API trả 0 nếu null. |
| `town05_filter_reasons` | json, null | Tổng hợp `{code, message, count}` của lý do gate; không chứa path hoặc suy đoán nguyên nhân vật lý. Mã gồm `TOWN05_INPUT_MISSING`, `TOWN05_COMPILE_FAILED`, `TOWN05_ACTOR_INIT_FAILED`, `TOWN05_RUNTIME_FAILED`. Lỗi hạ tầng không nằm trong bộ đếm này mà làm Run failed. |
| `status` | `queued` \| `running` \| `succeeded` \| `failed` | `queued` chờ worker nhận job |
| `step` | `read` \| `normalize` \| `detect` \| `parameters` \| `generate_and_sim` \| `done` | |
| `progress` | int | Tiến độ 0–100 cho UI |
| `scene_count` | int | Log đọc được |
| `event_count` | int | Event giữ lại |
| `processing_seconds` | number, null | Thời gian chạy thực của pipeline (worker ghi), dùng trong Báo cáo |
| `error_summary` | text, null | Lý do tổng quát nếu Run thất bại |
| `queue_job_id` | text, null | ID job do queue adapter trả về; không dùng làm ID Run |
| `attempt_count` | int | Số lần worker đã thực thi |
| `worker_heartbeat_at` | timestamptz, null | Dùng phát hiện job/worker bị treo |
| `notes` | text | Ghi chú màn Báo cáo |
| `dataset_source_ref` | text | AV2 split hoặc mã dataset nội bộ đã đăng ký; không phải absolute path. |
| `dataset_path_ref` | text, null | Path tương đối đã resolve dưới `INTERNAL_DATA_ROOT`; chỉ với `custom`. |
| `license_ref` | text, null | Tham chiếu license/ủy quyền của nguồn. |
| `pii_anonymized` | bool | Chỉ Run đã xác thực nguồn ẩn danh mới được bắt đầu. |
| `created_by` | uuid | Kỹ sư |
| `created_at`, `finished_at` | timestamptz | |

## Scene

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `run_id` | uuid | |
| `scene_id` | text | ID Argoverse, ví dụ `0a0a2bb7-c4f4-44cd-958a-9ee15cb34aca` |
| `status` | `imported` \| `failed` | |
| `error` | text, null | Scene lỗi không hủy Run |
| `sampling_hz` | number | AV2 motion thường là 10 |
| `coordinate_frame` | text | `scene_local` |
| `ego_track_id` | text, null | |
| `ego_is_proxy` | bool | Ego không phải AV. UI chỉ ghi "xe minh họa" khi đồng thời `ego_track_id` null (ego minh họa, R26a); ego là xe khác trong log thì UI ghi mã xe đó |
| `canonical` | jsonb | Schema mục dưới. Có thể để trống và trỏ `canonical_path` nếu payload lớn |
| `canonical_path` | text, null | File quỹ đạo đã chuẩn hóa |

`canonical` theo PRD, chỉ gồm trường thực sự đọc được:

```json
{
  "dataset": "argoverse2_motion",
  "scene_id": "0a0a2bb7-c4f4-44cd-958a-9ee15cb34aca",
  "sampling_hz": 10,
  "coordinate_frame": "scene_local",
  "actors": [
    {
      "track_id": "actor_01",
      "actor_type": "vehicle",
      "is_ego": false,
      "is_ego_proxy": true,
      "states": [
        {"timestamp": 0.0, "x": 1.2, "y": 3.4, "heading": 0.1, "vx": 5.0, "vy": 0.2}
      ]
    }
  ]
}
```

Thiếu `ax`/`ay` thì bỏ qua, không điền 0. Detector và generator phải chịu được trường vắng.

## Event

Hợp đồng giữa bộ phát hiện và phần còn lại. Detector trả các trường này. Orchestrator gán `id`, `run_id` và tạo scenario.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `code` | text | `EVT-001` trong Run |
| `run_id`, `scene_id` | uuid / text | |
| `event_type` | enum | `cut_in`, `hard_braking`, `pedestrian_crossing`, `oncoming_intrusion` (R57), `cut_out` (R58). |
| `track_ids` | text[] | Actor chính trước; cut-in thêm xe bị chen; thêm ego nếu ego lấy từ log. Từ detector 4.0.0 (R54) mọi event đều có xe bị ảnh hưởng (`other_id` của detector: xe bị chen, xe phía sau xe phanh, xe tới gần người đi bộ) và xe đó là ego. `oncoming_intrusion`: xe lấn làn, xe bị đối đầu (ego). `cut_out`: xe tách làn, ego, xe đứng/chậm phía trước (Obstacle) |
| `ego_track_id` | text, null | Null khi ego là ego minh họa (không có trong log). Event 4.0.0 luôn có ego từ log; ego minh họa chỉ còn ở event của Run cũ |
| `ego_is_proxy` | bool | `true` khi ego không phải xe ghi log (`AV`): ego là xe khác trong log hoặc ego minh họa |
| `start_time`, `end_time` | number | Giây tính từ frame đầu scene (`timestep × 0,1`) |
| `confidence` | number, null | UI hiển thị là độ tin cậy detector. Detector luật không có độ tin cậy nên trả `null`, không điền số giả. `rule_ml` ghi xác suất TP của model lọc (0–1, chưa hiệu chuẩn) |
| `parameters` | jsonb | Danh sách Parameter |
| `detector_name`, `detector_version` | text | `rule`: `av2-rule-detector` / `4.4.0` (R62: người đi bộ băng qua dải thân xe ngay trước đầu xe kể cả xe dừng nhường, khoảng hở ≤ 20 m, event thêm `pass_frames` / `pass_gap_min`, `min_ttc` null khi xe đứng; 4.3.0, R61: người đi bộ theo đường đi thực tế của xe, khoảng hở ≤ 15 m, phải bước vào đường xe đi, event thêm `min_gap` / `entry_frames` / `entry_lat_min`; 4.2.0, R60: người đi bộ phải có lúc ở trên lòng đường, Obstacle của cut-out nằm trên hướng chạy lúc đó của ego, event thêm `on_road_frames` / `obstacle_lat`; 4.1.0 thêm `oncoming_intrusion` R57 và `cut_out` R58, ba loại cũ giữ như 4.0.0; R54: phanh gấp cần xe sau bị ảnh hưởng, người đi bộ theo TTC trước đầu xe, cut-in bỏ ca xe chen không đổi làn; cut-in vẫn theo đường đi thực tế R43). `rule_ml`: `av2-rule-ml-detector` / `4.4.0+ml.<phiên bản model>`. Event của Run cũ giữ phiên bản lúc chạy (`2.0.0`, `3.0.0`, `4.0.0`, `4.1.0`, `4.2.0`, `4.3.0`) |
| `detector_config` | jsonb | Ngưỡng đã dùng (`DETECTOR_CFG` của `pipeline_core`). Với `rule_ml` đây là ngưỡng nới lỏng, và có thêm khóa `ml`: `{model_version, estimator, threshold}` của loại event đó |

### Model ML của detector (`rule_ml`)

Module `apps/api/scenariominer/pipeline_core/candidate_filter.py`. Thứ tự trong `RealPipeline`: luật với ngưỡng nới lỏng (`LOOSE_CFG`) → loại gia tốc vô lý → `candidate_features(ev, trk, mp)` → model chấm → giữ nếu `p ≥ ngưỡng của loại` → trích bản ghi logic.

Thư mục model (`CANDIDATE_MODEL_PATH`, trong repo là `models/event_filter/`) do `ml_labeling/train/train.ipynb` ghi ra:

| File | Nội dung |
|---|---|
| `meta.json` | `types` (thứ tự năm loại; lớp 0 của model là "không có gì"), `features` (tên cột theo đúng thứ tự lúc train, gồm `is_<loại>`), `thresholds` (loại → ngưỡng trong `[0, 1]`), `version` (ghi vào `detector_version`), `n_models` |
| `model_<i>.json` | Các XGBoost 6 lớp, định dạng JSON của XGBoost. Xác suất lấy trung bình |

Xác suất của một ca = `p(loại) / (p(loại) + p(không có gì))`. Đặc trưng không tính được là `NaN`. Run chọn loại mà model không có thì thất bại với lý do rõ ràng.

`wrong_way` và `lane_change` không thuộc enum hiện tại (xe đi ngược chiều thuộc `oncoming_intrusion`, R21). Nếu phạm vi mở rộng, cập nhật enum, form và detector đồng thời.

### Parameter

```json
{
  "key": "initial_gap",
  "label": "Khoảng cách lúc đầu",
  "unit": "m",
  "observed": 45,
  "range_min": 25,
  "range_max": 60,
  "range_source": "suggested",
  "value_source": "computed"
}
```

`observed` khóa. Sửa `range_min` hoặc `range_max` đổi `range_source` thành `edited` và đặt `sim_dirty` trên scenario. `value_source` (`observed` hoặc `computed`, xem bảng nguồn ở đầu file) cho biết `observed` đo trực tiếp hay tính từ quỹ đạo đã chuẩn hóa; Run mock không có trường này. Khoảng đề xuất là `observed × 0,8` đến `observed × 1,2` (cùng hệ số quét của notebook 03). Khoảng đề xuất nằm hẳn dưới cận dưới policy của biến thể (`variant_bounds.json`) thì Min = cận dưới, Max = max(`observed × 1,2`; Min × 1,2); `lane_change_duration` áp cả khi chỉ Min dưới cận 1,5 s (R44).

Bản nháp đang nhập trong form web là state tạm theo scenario ở trình duyệt, không phải cột JSONB hoặc bản ghi mới. Chỉ `PATCH /scenarios/{id}` mới cập nhật `range_min`/`range_max` và `sim_dirty`; client giữ chuỗi nhập qua polling và chỉ gửi số hữu hạn khi Min ≤ Max. Không thay đổi schema lưu trữ.

Khóa tối thiểu theo loại. Pipeline chỉ điền khóa tính được, generator không được bịa số. Với Run thật mới, thiếu khóa đến mức không sinh được `.xosc` thì R50 loại ứng viên trước khi lưu Event/Scenario; bản ghi cũ không thay đổi.

| Loại | Khóa |
|---|---|
| `cut_in` | `start_time` (s), `lane_change_duration` (s), `initial_gap` (m), `ego_speed` (m/s), `actor_speed` (m/s, R45, Run mới), `min_distance` (m) |
| `hard_braking` | `start_time` (s), `speed_before` (m/s), `speed_after` (m/s), `deceleration` (m/s²), `brake_duration` (s), `ego_speed` (m/s, R45, Run mới), `initial_gap` (m, R45, Run mới) |
| `pedestrian_crossing` | `start_time` (s), `ego_speed` (m/s), `pedestrian_speed` (m/s), `initial_distance` (m), `crossing_duration` (s), `min_distance` (m), `time_to_closest` (s) |
| `oncoming_intrusion` | `start_time` (s), `intrusion_duration` (s), `intrusion_depth` (m), `initial_gap` (m), `ego_speed` (m/s), `actor_speed` (m/s), `min_distance` (m) |
| `cut_out` | `start_time` (s), `lane_change_duration` (s), `initial_gap` (m), `obstacle_gap` (m), `ego_speed` (m/s), `actor_speed` (m/s), `obstacle_speed` (m/s) |

Nhãn tiếng Việt trên màn lấy từ `label`, không từ `key`.

#### Ánh xạ khóa từ pipeline (`pipeline_core`)

Pipeline tính một bản ghi kịch bản logic (`logical`, như một dòng `logical_scenarios.jsonl` của notebook 03) rồi ánh xạ sang khóa Parameter. Thời gian trong `logical` tính từ đầu cửa sổ kịch bản (`f0` = 2 s trước event, cắt theo đầu log), không phải từ đầu scene. Khoảng cách là vị trí actor trong hệ tọa độ của ego (dọc theo hướng ego tại `f0`).

| Loại | Khóa | Nguồn | `value_source` | Khi nào bỏ trống |
|---|---|---|---|---|
| `cut_in` | `start_time` | `lc_start`: lúc dịch ngang đạt 10% | `computed` | Dịch ngang ≤ 0,5 m |
| `cut_in` | `lane_change_duration` | `lc_duration`: 10% → 90% dịch ngang, tối thiểu 1 s | `computed` | Dịch ngang ≤ 0,5 m (notebook gốc điền mặc định 3 s, ở đây bỏ trống) |
| `cut_in` | `initial_gap` | `gap0` | `computed` | Không |
| `cut_in` | `ego_speed` | `ego_v0`: tốc độ xe bị chen (ego) tại `f0` | `observed` | Không (cut-in luôn có ego từ log) |
| `cut_in` | `actor_speed` | `actor_v0`: tốc độ xe chen tại `f0` (R45) | `observed` | Không. Scenario của Run trước R45 không có khóa này |
| `cut_in` | `min_distance` | min ‖vị trí actor − ego‖ trong log | `computed` | Không |
| `hard_braking` | `start_time` | `t_event` | `computed` | Không |
| `hard_braking` | `speed_before` | `brake_v_start` | `observed` | Không |
| `hard_braking` | `speed_after` | `brake_v_end` | `observed` | Không |
| `hard_braking` | `deceleration` | `brake_decel` = (`speed_before` − `speed_after`) / `brake_duration` | `computed` | Không |
| `hard_braking` | `brake_duration` | `event_dur` | `computed` | Không |
| `hard_braking` | `ego_speed` | `ego_v0`: tốc độ xe phía sau tại `f0` (R45) | `observed` | Ego minh họa. Scenario của Run trước R45 không có khóa này |
| `hard_braking` | `initial_gap` | `gap0`: khoảng cách dọc tâm–tâm tới xe phanh tại `f0` (R45) | `computed` | Ego minh họa. Scenario của Run trước R45 không có khóa này |
| `pedestrian_crossing` | `start_time` | `t_event` | `computed` | Không |
| `pedestrian_crossing` | `ego_speed` | `ego_v0` | `observed` | Ego minh họa |
| `pedestrian_crossing` | `pedestrian_speed` | `ped_v`: tốc độ trung bình trong event | `observed` | Không |
| `pedestrian_crossing` | `initial_distance` | `gap0` | `computed` | Ego minh họa |
| `pedestrian_crossing` | `crossing_duration` | `event_dur` | `computed` | Không |
| `pedestrian_crossing` | `min_distance` | min ‖vị trí người − ego‖ trong log | `computed` | Ego minh họa |
| `pedestrian_crossing` | `time_to_closest` | thời điểm đạt `min_distance` | `computed` | Ego minh họa |
| `oncoming_intrusion` | `start_time` | `t_event`: đầu đoạn lấn làn | `computed` | Không |
| `oncoming_intrusion` | `intrusion_duration` | `event_dur`: thời gian Actor ở làn ngược chiều | `computed` | Không |
| `oncoming_intrusion` | `intrusion_depth` | `intrusion_depth`: khoảng cách lớn nhất từ tâm Actor tới làn đúng chiều | `computed` | Không |
| `oncoming_intrusion` | `initial_gap` | `gap0` | `computed` | Không |
| `oncoming_intrusion` | `ego_speed` | `ego_v0` | `observed` | Không |
| `oncoming_intrusion` | `actor_speed` | `actor_v0` | `observed` | Không |
| `oncoming_intrusion` | `min_distance` | min ‖vị trí actor − ego‖ trong log | `computed` | Không |
| `cut_out` | `start_time` | `lc_start`: lúc Actor dịch ngang đạt 10% | `computed` | Dịch ngang ≤ 0,5 m |
| `cut_out` | `lane_change_duration` | `lc_duration`: 10% → 90% dịch ngang, tối thiểu 1 s | `computed` | Dịch ngang ≤ 0,5 m |
| `cut_out` | `initial_gap` | `gap0`: khoảng cách dọc tới Actor | `computed` | Không |
| `cut_out` | `obstacle_gap` | `obstacle_gap0`: khoảng cách dọc tới Obstacle | `computed` | Không |
| `cut_out` | `ego_speed` | `ego_v0` | `observed` | Không |
| `cut_out` | `actor_speed` | `actor_v0` | `observed` | Không |
| `cut_out` | `obstacle_speed` | `obstacle_v0` (chỉ hiển thị, không nhập cho biến thể) | `observed` | Không |

Trường AV2 không có (`ax`, `ay`, kích thước hộp bao) không được điền 0. Ego minh họa xem `rules.md` R26a.

Hệ số tốc độ trong bản ghi logic của biến thể và Concrete Scenario sinh theo lô (R45): áp `ego_speed = v` ghi `ego_v0 = v` và `ego_scale = v / ego_v0 gốc` (cả ba loại); áp `actor_speed = v` (cut-in) ghi `actor_v0 = v` và `actor_scale = v / actor_v0 gốc`; áp `pedestrian_speed = v` ghi `ped_v = v` và `actor_scale = v / ped_v gốc`, giữ `actor_v0` vì generator nhân `actor_scale` vào cả Init của người đi bộ. Init của `.xosc` dùng `ego_v0`/`actor_v0` mới (người đi bộ: `actor_v0 × actor_scale`), mọi mốc `ego_profile`/`actor_profile` nhân hệ số tương ứng; bản thân hai profile trong `logical.json` giữ số log. Áp `initial_distance = v` (người đi bộ) ghi `gap0 = v` và dời mọi điểm `actor_path` dọc theo `v − gap0 gốc`. Bản ghi gốc của Run không có hai hệ số này, hiểu là 1,0. Người đi bộ không nhận `start_time`, `crossing_duration` làm đầu vào Concrete Scenario (R45).

Người đi bộ trong `.xosc` (R41, `generator_version` 2.1.0): tốc độ Init là `actor_v0`, tốc độ theo thời gian lấy từ `actor_profile` của bản ghi logic. `pedestrian_speed` (`ped_v`) là số đo hiển thị, không phải lệnh tốc độ trong `.xosc`.

Đường đi người đi bộ (R42, `generator_version` 2.2.0): bản ghi logic (`logical.json`) có `actor_path` = danh sách `[t, x, y]` (s, m, m), cùng mốc với `actor_profile`, trong khung cố định của ego tại t = 0 (x dọc hướng ego lúc đầu, y sang trái). Điểm đầu trùng (`gap0`, `lat0`). `.xosc` dùng các điểm này làm polyline của đường đi, góc gấp bo tròn (R42), nên đường đi không qua đúng các điểm này. Bản ghi cũ không có `actor_path` thì dùng đường vuông góc theo `ped_dir`. `actor_path` không phải `Parameter` và không có khoảng min/max.

### Kết quả pipeline (`PipelineResult`)

Hợp đồng nội bộ giữa `PipelineAdapter.run(...)` và worker (`apps/api/scenariominer/pipeline.py`). Không phải payload API.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `scene_count` | int | Scene đọc và xử lý được |
| `events` | `PipelineEvent[]` | Event giữ lại, mỗi event thành một scenario |
| `scene_errors` | `{scene_id, reason}[]` | Scene lỗi (R9); `reason` không chứa path |
| `processing_seconds` | number, null | Thời gian chạy pipeline |
| `dropped_events` | int | Event detector bỏ vì gia tốc vô lý (< −8 m/s²) |
| `ml_rejected` | int, null | `rule_ml`: ca nghi ngờ model ML loại; null với `rule` |
| `geometry_rejected` | `{scene_id, event_type, track_ids, reason}[]` | R55: event bị bỏ vì c2 lỗi hoặc esmini không đạt; không chứa path |
| `town05_filtered` | int | Event bị Town05 preflight loại trước khi tạo Scenario |
| `town05_filter_reasons` | `{code, message, count}[]` | Tổng hợp lý do loại, không chứa path |

`PipelineEvent` mang các trường Event ở trên (`event_type`, `scene_id`, `start_time`, `end_time`, `confidence`, `parameters`, `track_ids`, `ego_track_id`, `ego_is_proxy`, `detector_*`), cùng dữ liệu tạo scenario. Mỗi PipelineEvent tạo một Event và Scenario gốc; scenario biến thể được tạo riêng theo R12a và không thuộc `PipelineResult`:

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `tags` | text[] | Tag gợi ý, theo cột `tags` của `scenario_library.csv` (notebook 03): thành phố (`miami`, `pittsburgh`…); `ego_tu_log` hoặc `ego_tong_hop`; `duong_cong` (đổi hướng > 15°); cut-in: `chen_trai` (`lat0` > 0) / `chen_phai`; hard braking: `phanh_rat_gap` (`brake_decel` > 5 m/s²) / `phanh_gap`, `phanh_khan_cap` (severity `emergency`); `xung_dot_va_cham` / `xung_dot_nghiem_trong` (esmini: chồng hộp bao hoặc TTC ≤ 1,5 s; chỉ khi ego lấy từ log, R26a); `near_edge` (chạm 1,5 s đầu/cuối log) |
| `xosc` | text, null | Nội dung `.xosc`; null nếu không sinh được (thiếu tham số hoặc lỗi trích) |
| `xodr` | text, null | OpenDRIVE đi kèm (R15): bản đồ AV2 chuyển đổi cho kịch bản gốc c2 (R55), đường thẳng tối giản cho biến thể, Run cũ và mock |
| `logical` | json, null | Bản ghi kịch bản logic, lưu cạnh `.xosc` để chạy lại esmini và đo sai số |
| `simulation` | object | `xml_status`, `sim_status`, `rmse_longitudinal`, `rmse_lateral`, `conflict_level` (`khong` \| `nhe` \| `nghiem_trong` \| `va_cham`, chỉ dùng để gắn tag, không lưu cột riêng), `trajectory` (quỹ đạo esmini, lưu thành `trajectory.json`), `physics` (kết quả kiểm tra vật lý R14a, chép vào `physics_status`/`physics_checks`), `failure_reason`, `log` |

Worker lưu `xosc`, `xodr`, `logical`, log mô phỏng và quỹ đạo esmini (`trajectory.json`: `dt`, `duration`, `actor_kind`, `entities.{Ego,Actor,Obstacle?,Bg1..Bg5}.{t,x,y,h,speed}`; `Obstacle` chỉ có ở `cut_out`, R58) dưới `scenarios/<scenario_id>/` trong storage, rồi chép `simulation` vào Scenario. Kịch bản gốc c2 (R55) có thêm `BgPed1..BgPed10` (người đi bộ nền) trong `trajectory.json` và file `log_tracks.json` (R56; `PipelineEvent.log_tracks`): `dt`, `duration`, `entities.{Ego,Actor,Bg*,BgPed*}.{track_id,kind,t,x,y,h,speed}` (quỹ đạo log mỗi 0,1 s của các thực thể có trong `.xosc`), `others[]` (đối tượng log khác có lúc cách Ego ≤ 60 m, thêm `object_type`), `map.lanes[].{left,right,intersection}` và `map.crossings[]` (ranh làn, vạch qua đường AV2 quanh sự kiện). Tọa độ là tọa độ bản đồ AV2 như `.xodr` c2; t = 0 trùng t = 0 của esmini. Biến thể, Run cũ và scenario đường thẳng không có file này. Bản ghi `logical.json` có thêm `background_actors` (danh sách tối đa 5 xe nền có thật từ log: `name`, `track_id`, `lane`, `s_offset`, `v0`, `speed_profile`; rỗng nếu log không có xe phù hợp, R43). Các tham số đầu vào có `range_min`/`range_max` lấy từ `variant_bounds.json` (`range_source: "policy"`, R44). `MockPipeline` để `xosc = null`; worker khi đó ghi file placeholder có chữ MOCK như trước.

Với Run thật, worker preflight mọi ứng viên trên CARLA trước transaction lưu Event/Scenario. Input, log gọn, kết quả và `admission.json` của mỗi ứng viên nằm trong `runs/<run_id>/town05/<attempt_id>/<candidate>/`; báo cáo ghi scene/event nguồn, policy, map/version, thời gian, kết quả và mã/lý do, không chứa absolute path. Preflight pass không tạo video, telemetry, physics result hoặc ReviewSimulation, không có `town05_artifacts` trên PipelineEvent. Chỉ khi engineer/reviewer chủ động yêu cầu CARLA trong Hàng duyệt mới tạo job ghi ba góc và telemetry theo R19a. Preflight không xác thực camera/encoder/frame coverage/sync. Không đổi `Scenario.sim_status` esmini. Các trường Town05 vẫn nullable để tương thích volume và Run cũ.

Cảnh báo ScenarioRunner `Not all actors were spawned` được ghi sớm bằng kết quả ứng viên `status=filtered`, `code=TOWN05_ACTOR_INIT_FAILED`, sau khi dừng runner và dọn actor mới của lượt đó, kể cả `Bg*`. Các bộ đếm/lý do hiện có phản ánh ứng viên bị loại; không thêm schema, không sửa bằng chứng của Run cũ. Lỗi hạ tầng hoặc cleanup chưa xác nhận vẫn ghi Run thất bại.

Khi lệnh đọc RPC trước runner gặp lỗi kết nối tạm thời, thư mục ứng viên/job có thêm `carla_rpc.json`: phiên bản chẩn đoán, giới hạn 3 lần và lịch sử có giới hạn gồm operation, attempt, thời điểm UTC, reason (`timeout`, `connection`, `rpc`) và status (`retrying`, `recovered`, `exhausted`). Không lưu endpoint, exception thô hay absolute path. Không thêm cột DB hoặc thay đổi bằng chứng Run cũ; lỗi hết lượt không tăng bộ đếm scenario bị loại.

## Scenario

Các ca demo CARLA là tài nguyên tĩnh gồm mã scenario nguồn, loại sự kiện, video và gói OpenSCENARIO. Chúng không tạo bản ghi Scenario hay kết quả mô phỏng trong PostgreSQL.

Scenario biến thể vẫn là một Scenario/Event riêng trong cùng Run. `parent_scenario_id` liên kết tới scenario nguồn; `variant_parameters` lưu các giá trị đầu vào đã chọn. Mã hiển thị thêm hậu tố `-V01`, `-V02`, …; UUID của Scenario/Event là khóa nội bộ. Các tham số đầu vào có `selected_value`; số đo đầu ra được tính lại từ mô phỏng. Artifact `.xosc`, `.xodr`, `logical.json`, log và trajectory nằm trong thư mục riêng `scenarios/<variant_id>/`; scenario nguồn và artifact cũ không đổi.

`ScenarioVariantJob` lưu `id`, `source_scenario_id`, `requested_by`, `values`, `status` (`queued`, `running`, `succeeded`, `failed`), `error`, `scenario_id` và mốc thời gian. Job sinh từ lô có thêm `batch_id` (uuid, null; chung cho mọi job của một lần bấm sinh lô) và `selection` (JSONB, null). Lô theo mức nguy hiểm (R51) ghi `selection = {mode: "criticality", model_version, predicted_level, predicted_min_ttc, widened}`: `predicted_level` là `va_cham` \| `nghiem_trong` \| `nhe` \| `khong`, `predicted_min_ttc` (s) null khi không tiếp cận, `widened` đúng khi bộ lấy từ miền nới ngoài Min/Max đã lưu. Lô engineer tick từ gợi ý (R52) ghi `selection = {mode: "picked", model_version, predicted_level, predicted_min_ttc, widened}`, các giá trị do backend tính lại khi nhận. Biến thể đơn lẻ và job cũ để hai cột null; `ensure_schema()` thêm cột nullable. API enqueue job; worker khóa dòng job và scenario nguồn, chỉ chuyển `running` khi job còn `queued` và nguồn còn `draft`. Id Scenario biến thể trùng id job để thư mục `scenarios/<job_id>/` xác định được trước khi có dòng Scenario. Thư mục đó chỉ còn sau transaction ghi Scenario; lỗi sinh hoặc worker hàng đợi mặc định khởi động lại khi job còn `running` mà chưa có Scenario thì xóa thư mục và đánh job `failed`. Job thành công nghĩa là đã tạo được Scenario; kết quả mô phỏng được đọc riêng từ `Scenario.sim_status` và có thể là `failed`/`unknown`.

### ReviewSimulation

Hàng duyệt dùng bản ghi này cho lần chạy CARLA. Replay 2D dùng quỹ đạo đã lưu, còn launcher esmini đọc ZIP của scenario.

ZIP tải về dùng cùng cặp artifact đã lưu của scenario. Thư mục `esmini/` giữ nguyên cặp tệp. Thư mục `carla/` chứa OpenSCENARIO 1.0 đã chuyển đổi, bản sao OpenDRIVE cùng tên và `scenariominer_vehicle_control.py` (controller xe phanh tối đa 1,0 mà `.xosc` gán qua `ControllerAction`, R40). Việc tải ZIP không cần job CARLA.

Một lần chạy do engineer hoặc reviewer yêu cầu; requested_by lưu đúng tài khoản khởi chạy. Không đổi schema. Gồm `id`, `scenario_id`, `requested_by`, `simulator` (`esmini` hoặc `carla`), `status` (`queued`, `running`, `succeeded`, `failed`), các mốc tạo, bắt đầu và kết thúc, cùng lý do thất bại nếu có. File nằm dưới `scenarios/<scenario_id>/review/<id>/` trên volume chung. esmini lưu `trajectory.json`. CARLA lưu `video.mp4` (góc chase, cũng là tên artifact tương thích với job cũ), `video_driver.mp4`, `video_top.mp4` và `manifest.json`. `available_views` là metadata dẫn xuất từ file thực có, không cần migration database; job cũ có `video.mp4` được trả `available_views: ["chase"]`. CARLA chuyển bản OpenSCENARIO sang phiên bản 1.0 và dùng đường OpenDRIVE của scenario. Cả ba clip của job mới phải có đoạn thời gian chung, đồng bộ theo frame/timestamp mô phỏng, và được công bố cùng nhau sau khi đã ghi xong. Lỗi kết nối CARLA ghi lại endpoint worker không tới được; thông báo phải hướng tới cấu hình `CARLA_HOST`/`CARLA_PORT` và dịch vụ CARLA, không yêu cầu reviewer bật simulator trên máy client. Các trạng thái XML, mô phỏng và RMSE của Scenario tiếp tục phục vụ cổng gửi duyệt và thư viện.

### CameraView

Giá trị chuẩn dùng trong API, artifact manifest và UI:

| Giá trị | Nhãn UI | Artifact CARLA | Preset esmini |
|---|---|---|---|
| `chase` | Bám sau ego | `video.mp4` | `fixed` |
| `driver` | Tầm nhìn tài xế | `video_driver.mp4` | `driver` |
| `top` | Từ trên xuống | `video_top.mp4` | `top` |

`manifest.json` ghi phiên bản manifest, simulator, thời lượng, FPS, độ phân giải, các view đã ghi và thời gian mô phỏng bắt đầu/kết thúc dùng chung. Bản ghi ReviewSimulation vẫn là một job CARLA cho cả ba góc; không tạo job riêng theo camera. Trình chiếu và khung phóng to dùng các artifact hiện có trên timeline chung.

Phím tắt trong khung phóng to và trạng thái toàn màn hình của trình duyệt là trạng thái giao diện theo phiên, không được lưu vào `ReviewSimulation` hay manifest. Chúng thao tác trên timeline và tập `available_views` hiện có; mũi tên trái/phải tua từng 1 giây.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `code` | text | `SCN-AV2-0108`. File tải về là `{code}.xosc` |
| `event_id` | uuid | Một-một trong luồng cơ bản |
| `run_id` | uuid | |
| `status` | enum | Bên dưới |
| `tags` | text[] | |
| `xosc_artifact_id` | uuid | Tham chiếu Artifact cho `.xosc` hiện hành |
| `xodr_artifact_id` | uuid, null | Tham chiếu Artifact `.xodr` nếu có |
| `xml_status` | `unknown` \| `valid` \| `invalid` | |
| `sim_status` | `unknown` \| `passed` \| `failed` | |
| `sim_dirty` | bool | Đúng sau khi sửa khoảng |
| `longitudinal_error_m`, `lateral_error_m` | number, null | Lệch dọc / ngang |
| `physics_status` | `unknown` \| `passed` \| `warning`, null | Kiểm tra vật lý quỹ đạo esmini (R14a). Chỉ là cảnh báo, không tham gia điều kiện submit. Null với bản ghi cũ, hiểu như `unknown` |
| `physics_checks` | JSONB, null | `{version, status, violations[], metrics, unchecked[]}`. `unchecked`: phần chưa kiểm được, mỗi mục `{actor, check, reason}` với `check` là `all`, `jump`, `kinematics` hoặc `collision`; không rỗng thì `status` không thể là `passed` (R14a). Bản ghi cũ không có khóa này. Mỗi vi phạm: `code`, `actor` (`Ego`, `Actor` hoặc `Ego+Actor`), `value`, `limit`, `unit`, `t` (giây, lần đầu), `count`. `metrics` theo actor: `max_speed`, `max_accel`, `max_decel`, và với xe thêm `max_lat_accel`, `max_friction_ratio`, `max_jerk` |
| `conflict_level` | `va_cham` \| `nghiem_trong` \| `nhe` \| `khong`, null | Mức xung đột đo trên quỹ đạo esmini (`ttc_level`, R51), ghi ở mọi lần esmini cho ra quỹ đạo. Null khi không có quỹ đạo, Run mock, hoặc bản ghi trước R51. Sửa khoảng (R11) đặt lại null tới lần chạy thử sau |
| `min_ttc` | number, null | TTC nhỏ nhất (s) trên quỹ đạo esmini (`simulate.min_ttc`); null khi không tiếp cận hoặc chưa có quỹ đạo. Đọc cùng `conflict_level` để phân biệt |
| `sim_log_artifact_id` | uuid, null | Tham chiếu log mô phỏng |
| `simulator` | `esmini` | Cố định trong MVP. |
| `generator_version` | text | |
| `failure_reason` | text, null | Câu hiện trên dải kết quả. Không chứa absolute path: log thô của esmini chỉ nằm ở `simulation.log` (R27) |

Mã vi phạm vật lý (R14a): `INIT_OVERLAP`, `COLLISION`, `SPEED_JUMP`, `POSITION_JUMP`, `ACCEL_EXCEEDED`, `DECEL_EXCEEDED`, `FRICTION_EXCEEDED`, `JERK_EXCEEDED`, `PED_SPEED_EXCEEDED`, `PED_ACCEL_EXCEEDED`. CLI CARLA có thêm `TRACKING_ERROR` (tốc độ CARLA lệch quỹ đạo esmini cùng scenario) và `COLLISION_SENSOR` (cảm biến va chạm CARLA, dựa trên lưới 3D nên có thể báo va chạm khi hộp bao mặc định 4,5 × 1,8 m không chồng nhau); hai mã này không lưu vào Scenario. CLI CARLA bỏ tick khởi tạo (xe vừa spawn đứng yên rồi được đặt vận tốc) khỏi quỹ đạo: t = 0 là tick đầu tiên actor có tốc độ, và `metrics.<actor>.init_velocity_set = true` ghi lại lần đặt vận tốc đó thay vì báo `SPEED_JUMP`.
| `submitted_at`, `submitted_by` | | |
| `decided_at`, `decided_by` | | Quyết định mới nhất |

## Artifact

Metadata cho file bền vững; bytes nằm trong storage adapter, không nằm trong PostgreSQL.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `owner_type` | `run` \| `scenario` | Chủ sở hữu logic |
| `owner_id` | uuid | Run hoặc Scenario |
| `kind` | `canonical` \| `xosc` \| `xodr` \| `simulation_log` \| `simulation_result` | Loại artifact |
| `storage_key` | text | Key tương đối, ví dụ `scenarios/<id>/scenario.xosc`; không lưu absolute path |
| `size_bytes` | bigint | |
| `sha256` | text | Kiểm tra toàn vẹn |
| `content_type` | text | MIME type |
| `created_at` | timestamptz | |
| `status` | `available` \| `missing` \| `corrupt` \| `deleted` | Trạng thái kiểm tra/retention |

`SCENARIOMINER_STORAGE_ROOT` là cấu hình triển khai, không lưu trên từng Scenario. Local filesystem phải trỏ vào persistent volume dùng chung cho API/worker. Mặc định Linux `/var/lib/scenariominer/artifacts`; Windows dev `D:\ScenarioMinerData\artifacts`. Không dùng repo, container layer hoặc temp directory. Backup/restore phải giữ đồng bộ metadata DB với bytes trong storage.

### Trạng thái

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: Gửi duyệt, mô phỏng đạt và khoảng chưa đổi
    submitted --> approved: Chấp nhận
    submitted --> rejected: Không dùng, có lời nhắn
    submitted --> changes_requested: Nhờ sửa, có lời nhắn
    changes_requested --> draft: Kỹ sư sửa khoảng
    draft --> submitted: Gửi lại sau Chạy lại
    approved --> [*]
    rejected --> [*]
```

`approved` và `rejected` không tự mở lại. Sửa một bản đã chấp nhận không nằm trong luồng cơ bản.

## Gợi ý tham số bằng LLM (R45–R49)

Áp dụng cho `cut_in`, `hard_braking`, `pedestrian_crossing`. Lớp LLM chỉ thêm một bảng (`ParameterAssist`). Lô Concrete Scenario và mã lô thuộc phần sinh lô; mục này không định nghĩa lại. R48–R49 hoãn, nên chưa có object nào đọc kết quả esmini của lô.

### Tham số đầu vào theo loại (R45)

Khóa nhận được trong `values` của `compute_derived`, trong `Constraint.quantity` và trong `search_ranges`. Chỉ những khóa Scenario có Parameter và có giá trị đo; ego minh họa không có khóa ego.

| Loại | Khóa đầu vào |
|---|---|
| `cut_in` | `start_time`, `lane_change_duration`, `initial_gap`, `ego_speed`, `actor_speed` |
| `hard_braking` | `start_time`, `speed_before`, `speed_after`, `brake_duration`, `ego_speed`, `initial_gap` |
| `pedestrian_crossing` | `ego_speed`, `pedestrian_speed`, `initial_distance` |

### Đại lượng dẫn xuất (R46)

Không phải bảng và không phải `Parameter`. Module tính trả object dưới đây; object có trong kết quả hàm `compute_derived` của LLM và trong lời đáp lỗi `NO_FEASIBLE_POINT`. Không lưu cột.

| Khóa | Kiểu | Ghi chú |
|---|---|---|
| `model_version` | text | Phiên bản mô hình động học nhanh, bắt đầu `1.0.0` |
| `event_type` | text | |
| `ego_synthetic` | bool | Ego minh họa (R26a): đại lượng có ego là trên xe minh họa |
| `values` | object | Bộ giá trị đầu vào đầy đủ đã tính (khóa vắng lấy giá trị đo) |
| `min_ttc` | number, null | s, như `simulate.min_ttc`; null khi không tiếp cận |
| `collision` | bool, null | Hai hộp bao chồng nhau theo mô hình |
| `predicted_conflict` | text, null | `va_cham`, `nghiem_trong`, `nhe`, `khong` theo `ttc_level` |
| đại lượng theo loại | number, null | Bảng dưới |
| `feasible` | bool | Thỏa mọi điều kiện R46 |
| `rejections` | text[] | Mã điều kiện vi phạm, rỗng khi khả thi |

Các khóa trên là null khi bộ giá trị bị `CONCRETE_INVALID` (mô hình không chạy).

| Loại | Đại lượng | Đơn vị, ghi chú |
|---|---|---|
| `cut_in` | `gap_at_lc_start` | m, khoảng hở cản–cản tại `lc_start` |
| `cut_in` | `ttc_at_lc_start` | s, null khi không tiếp cận |
| `cut_in` | `min_gap` | m, khoảng hở nhỏ nhất từ `lc_start`; ≤ 0 là chồng dọc |
| `cut_in` | `thw_at_entry` | s, THW tại `lc_start + lc_duration / 2` (chỉ đọc, không dùng làm ràng buộc) |
| `hard_braking` | `brake_decel` | m/s², `(speed_before − speed_after) / brake_duration` |
| `hard_braking` | `gap_at_brake_start` | m, khoảng hở tại `start_time` |
| `hard_braking` | `ttc_at_brake_start` | s, null khi không tiếp cận |
| `hard_braking` | `min_gap` | m, khoảng hở nhỏ nhất từ `start_time` |
| `pedestrian_crossing` | `ttc_at_entry` | s, lúc người đi bộ lần đầu vào hành lang đường đi của ego ở phía trước; null khi không vào hoặc không tiếp cận |
| `pedestrian_crossing` | `closest_distance` | m, khoảng cách tâm nhỏ nhất |
| `pedestrian_crossing` | `ped_speed_max` | m/s, tốc độ lớn nhất của `actor_profile × actor_scale` |

Mã `rejections`: chung `OUT_OF_RANGE`, `CONCRETE_INVALID`, `PROFILE_ACCEL_EXCEEDED`; cut-in `ACTOR_NOT_AHEAD`, `EGO_TOO_SLOW`, `NOT_CUT_IN_THW`; hard braking `ACTOR_NOT_AHEAD`, `NOT_HARD_BRAKING`; người đi bộ `PED_SPEED_EXCEEDED`.

### Ràng buộc (`Constraint`)

Object JSON trong `ParameterAssist.proposal` và trong đầu vào tùy chọn của nút sinh lô: `{quantity, min, max}`. `quantity` là khóa đầu vào của loại, `min_ttc`, hoặc đại lượng số theo loại ở bảng trên trừ `thw_at_entry`. `min`/`max` là số hữu hạn theo đơn vị của đại lượng, có ít nhất một cận, `min ≤ max`. Đại lượng null kiểu TTC (`min_ttc`, `ttc_at_*`) nghĩa là vô cùng: chỉ thỏa ràng buộc không có cận trên. Đại lượng null khác không thỏa ràng buộc nào. Hàm lọc của R46 nhận danh sách bộ giá trị ứng viên, `Constraint[]` và `relax` (mã điều kiện đúng chuẩn được bỏ: cut-in `ACTOR_NOT_AHEAD`, `EGO_TOO_SLOW`, `NOT_CUT_IN_THW`; hard braking `ACTOR_NOT_AHEAD`, `NOT_HARD_BRAKING`), trả bộ được giữ và số bị loại theo mã `rejections` còn áp cộng `CONSTRAINT`. Ràng buộc và `relax` đi cùng nhau khi áp vào lô.

### Xem trước lô (`preview_batch`, R46)

Không lưu DB. Kết quả hàm LLM gọi và `ParameterAssist.proposal.batch_preview`.

| Khóa | Kiểu | Ghi chú |
|---|---|---|
| `model_version` | text | |
| `batch_size` | int | N: số Concrete Scenario tối đa một lần bấm sinh lô, mặc định 10 |
| `sampled` | int | Số ứng viên rải ngẫu nhiên đều trong miền (2 000, hạt giống cố định) |
| `feasible_count` | int | Số ứng viên khả thi và thỏa ràng buộc |
| `yield` | number | `feasible_count / sampled` |
| `enough` | bool | `feasible_count ≥ batch_size` |
| `rejected_by_reason` | object | `{mã: số ứng viên}` theo điều kiện vi phạm đầu tiên, gồm `CONSTRAINT` |
| `kept_ranges` | object | `{key: [min, max]}` khoảng giá trị của từng tham số trong các bộ đạt; rỗng khi không có |
| `target` | text, null | Đại lượng mục tiêu để chia nấc (đại lượng dẫn xuất đầu tiên có ràng buộc); null khi không có |
| `distribution` | `[{from, to, count}]` | Số bộ đạt theo 5 nấc của `target` |
| `examples` | `[{values, <target>, predicted_conflict}]` | Tối đa 3 bộ đạt, chọn từ các nấc khác nhau |
| `ranges` | object | `{key: [min, max]}` miền đã rải |

`check_feasibility` (lưới đều, `bounds`, hộp thu hẹp `suggested`, `suggested_yield`) vẫn có trong module nhưng chỉ là thông tin phụ, không vào `ParameterAssist`.

### ParameterAssist

Mỗi lần gọi LLM một dòng (R47), kể cả lần lỗi. Không cập nhật đè.

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | |
| `scenario_id` | uuid | Scenario nguồn (`cut_in`, `hard_braking` hoặc `pedestrian_crossing`) |
| `kind` | `intent` | R47. Giá trị `explain` dành cho R49 (hoãn) |
| `prompt_text` | text | Câu kỹ sư gõ, tối đa 500 ký tự |
| `status` | `succeeded` \| `invalid_output` \| `no_feasible_point` \| `timeout` \| `unavailable` \| `error` | |
| `error_code` | text, null | `LLM_OUTPUT_INVALID`, `NO_FEASIBLE_POINT`, `LLM_TIMEOUT`, `LLM_UNAVAILABLE` hoặc `LLM_ERROR` |
| `provider` | text | `anthropic` |
| `model` | text | Tên model lấy từ cấu hình lúc gọi |
| `prompt_version` | text | Phiên bản system prompt và schema đầu ra |
| `request_context` | jsonb | Đúng phần đã gửi cho LLM ngoài câu mục tiêu: loại tình huống, `ego_synthetic`, tham số đầu vào (khóa, đơn vị, `observed`, Min/Max, `allowed_min`/`allowed_max` của V1), đại lượng dẫn xuất tại giá trị đo, ngưỡng. Không có log, `scene_id`, track id, path, token, tài khoản (R47) |
| `tool_calls` | jsonb | `[{name, arguments, result, ms}]` theo thứ tự gọi, tối đa 8 |
| `raw_output` | text, null | Đầu ra thô cuối cùng của LLM |
| `proposal` | jsonb, null | Đầu ra đã kiểm: `{constraints, relax, search_ranges, range_changes, batch_preview, explanation}`. Null khi lỗi |
| `validation` | jsonb, null | `{errors[], warnings[], batch_preview, unverified_numbers[]}` do backend tính lại, không lấy từ LLM. `warnings` có `NOT_ENOUGH_FOR_BATCH` khi có bộ đạt nhưng ít hơn N |
| `input_tokens`, `output_tokens` | int, null | Cộng mọi lượt theo phản hồi của provider |
| `latency_ms` | int | Tổng thời gian, gồm mọi lượt gọi hàm |
| `requested_by` | uuid | Engineer hoặc admin |
| `created_at` | timestamptz | |

`search_ranges` là `[{key, min, max}]` do LLM đề xuất, chỉ để nới Min/Max. `range_changes` là `[{key, current_min, current_max, min, max}]` do backend dựng từ `search_ranges` để hiện "Min/Max hiện tại → nới"; engineer tự sửa cột Min/Max nếu đồng ý. Cả hai chỉ hiển thị (R47). Bảng tạo bằng `create_all` như các bảng hiện có.

Cấu hình máy chủ (không lưu DB): `ANTHROPIC_API_KEY` và `PARAM_LLM_MODEL` (mặc định `claude-opus-5-5`). Thiếu key thì R47 trả `LLM_UNAVAILABLE`; R46 vẫn chạy.

## Review

Mỗi quyết định một dòng. Không cập nhật đè.

| Trường | Kiểu |
|---|---|
| `id` | uuid |
| `scenario_id` | uuid |
| `decision` | `approve` \| `reject` \| `request_changes` |
| `comment` | text, null với `approve`, bắt buộc với hai quyết định kia |
| `actor_id` | uuid |
| `created_at` | timestamptz |

## Label

Nhãn tay. Không có dòng nào cho Run thì báo cáo không có phần trăm.

| Trường | Kiểu |
|---|---|
| `id` | uuid |
| `run_id` | uuid, null | Null nếu nhãn gắn dataset, không gắn một lần chạy |
| `scene_id` | text |
| `event_type` | enum event |
| `track_ids` | text[] |
| `start_time`, `end_time` | number |
| `labeled_by` | uuid |

Ngưỡng chồng thời gian không nằm trong bảng. Đó là cấu hình `EVAL_TIME_OVERLAP`. Chưa đặt thì không tính TP/FP/FN.

Bản đầu chưa có bảng Label trong PostgreSQL. Nhãn tay đang lưu dạng CSV đúng cột trên ở `report/labels/` (`track_ids` nối bằng `;`, `run_id` trống vì nhãn gắn dataset `av2_val`, `labeled_by` là mã ẩn danh). Đi kèm là danh sách ứng viên đã được xem (`reviewed_predictions`), vì precision theo mẫu (R23a) cần biết mẫu nào đã xem. Cách đo và kết quả ở `report/precision_v2.md`.

## User

Tài khoản demo.

| Trường | Kiểu |
|---|---|
| `id` | uuid |
| `name` | text |
| `role` | `engineer` \| `reviewer` |

## Việc không có bảng riêng trong bản đầu

Cụm kịch bản và mô tả scenario bằng LLM. Thêm sau thì thêm bảng, không nhét vào `status` của scenario. Gợi ý tham số bằng LLM (cut-in, hard braking, người đi bộ) có bảng riêng `ParameterAssist`; bảng cho lô Concrete Scenario thuộc phần sinh lô.

Bối cảnh review CARLA: không đổi schema; thời tiết minh họa ban ngày được ghi vào carla.xosc, cấu hình camera nằm ở runner. Video đã lưu giữ nguyên; job mới mới nhận cấu hình ánh sáng mới.

Tải bản đồ CARLA: không đổi schema; lỗi load_world timeout chỉ làm job thất bại khi kiểm tra lại vẫn không có Town05_Opt.

Tốc độ xem và tooltip timeline là state client của player, mặc định 1×, không thêm schema hay metadata job. Mốc trên timeline luôn là giây mô phỏng gốc.

Bố cục viewer và góc chính là state client, không đổi schema/job/manifest.

Mặc định Hàng duyệt chọn CARLA và một góc lớn (chase), các góc phụ nhỏ hơn. Không tự enqueue job khi mở màn hình; không có video thì hiển thị trạng thái và nút chạy. Không đổi API/schema.


Trạng thái hệ thống là state client từ /health, không đổi schema. Worker/CARLA đọc heartbeat có TTL; không có heartbeat hiển thị Chưa nhận heartbeat.


Service health không lưu DB. Redis key scenariominer:health:worker / carla chứa checked_at (UTC ISO), carla (connected/unavailable); TTL 30 giây. Client hiển thị timestamp heartbeat, không suy diễn từ cấu hình.


ReviewSimulation thêm physics_result JSON nullable. Job cũ null. Artifact job chứa control_log.csv và physics.json. Kết quả gồm status, reason, version, map, reference_sha256, metrics, violations, comparison và video_time_offset (null khi chưa xác minh).
## Hậu kiểm CARLA tự động
ReviewSimulation thêm origin, priority, source_fingerprint và media_status nullable để giữ legacy. CarlaEndpoint giữ owner job, trạng thái idle/running/recovery. Hàng queued trong DB là outbox, dispatcher định kỳ quét lại. Physics giữ policy version và lịch sử chấm lại theo job.

Không thêm schema cho sửa lỗi khóa/cleanup: owner/state/interactive_streak được đọc mới và chuyển cùng transaction sau khi lấy advisory lock chung. Transaction nhường lượt kết thúc trước unlock; exception ngoài dự kiến trong preflight giữ owner và chuyển recovery. Không xác nhận unlock thì loại kết nối vật lý khỏi pool. Camera tạo dở không trở thành artifact; lỗi cleanup được ghi bằng `recovery_required` trong thư mục job hiện có.


ZIP d?ng `Run.dataset`, `Run.dataset_path_ref` v? `Event.scene_id` ?? x?c ??nh th? m?c log ngu?n; kh?ng th?m tr??ng schema. Bi?n th? gi? scene_id ngu?n. Th? m?c ???c ??ng g?i t?i g?c ZIP, gi? t?n v? c?u tr?c con.


Run m?i l?u `town05_validation_mode` = `preflight` ho?c `disabled` ngay khi t?o. Null l? d? li?u c?. Manifest review ghi map th?c t? v? l? do fallback.


- `review_simulations.simulator`: nhận thêm giá trị `carla_opendrive` (cùng độ dài `String(20)`, không cần migration schema). Fingerprint của `carla_opendrive` tách riêng với `carla` (Town05) để hai chế độ lưu job và artifact độc lập.


### OpenDRIVE visual layer (opt-in)
Worker-only CARLA_OPENDRIVE_VISUAL_CONFIG selects a source-hash-bound, reviewed roadside catalog/config. Geometry, spawn and controller inputs remain unchanged. Only owned static props are collision-disabled; missing ground/corridor evidence rejects placement. visual_placement.json records decisions. No API/schema/UI controls added. Setup/cleanup failures fail the job and unconfirmed cleanup requires endpoint recovery. See docs/opendrive_visuals.md.

OpenDRIVE review refresh: redraw source lane markings on the capture world after actors spawn; generated-apron dressing uses only ground-confirmed roadside positions, bounds and actor/visibility exclusions, never extends roads. UI calls this the scenario source map, including legacy straight templates. Existing videos remain historical; new review jobs are requested explicitly.

OpenDRIVE visual correction: omit debug markings inside junctions, deduplicate boundary segments, and remove duplicate pre-capture paint. Apron placement protects junction lanes using their actual width plus clearance (no extra blanket 15 m radius). OpenDRIVE ScenarioRunner wrapper skips waypoint extension when LocalPlanner queue is empty, preserving its built-in stop behavior instead of deque crash/hang. No route invented, no timeout increase.
<!-- CARLA review audit: monitor bounded runner logs during capture; fail on runner traceback even with exit 0. Telemetry cleanup attempts stop and destroy independently for every sensor, and unconfirmed cleanup requires endpoint recovery. Inconclusive evidence records a specific reason code; video success does not establish motion fidelity. -->
<!-- OpenDRIVE visual v3: source-road review uses shared daylight sky scattering and RGB exposure settings, recorded in manifest; generated-apron catalog prioritizes visible trees over miniature garden props. Existing placement clearances and authoritative geometry are preserved. Town05/admission weather stays unchanged. -->


OpenDRIVE cooked mesh catalog: reviewed visual assets may use static.prop.mesh with an explicit /Game/Carla/Static/ object path and unit scale. Persist path and measured pivot/base offset in placement metadata; validate nonempty runtime bounds and full clearance before capture. Only owned visual actors have collision disabled. Buildings require full ground support; missing support skips placement. This uses individual installed meshes, never reference-town road/terrain geometry. No API/schema changes.

OpenDRIVE scenery v4: the built-in apron preset uses measured small cooked meshes (kiosk and bushes) alongside trees; all existing lane/actor clearances, full ground probes and collision isolation remain mandatory. Catalog is deterministic and versioned in media metadata. This is illustrative roadside scenery, not inferred real buildings. New renders only; source geometry and old artifacts remain unchanged.

OpenDRIVE marking renderer v4 supersedes blanket junction omission: draw only solid/broken boundaries declared by waypoint roadMark metadata, suppress duplicate segments and segments entering another lane interior. Never infer yellow center lines from lane id. Geometry/collision and source files are unchanged; visual debug lines only. Validate junction and non-junction cases before deployment.

V4 lane-marking preparation runs before ScenarioRunner starts, to avoid consuming short scenario duration before camera initialization. Capture initialization only creates telemetry and cameras; geometry/source unchanged.

OpenDRIVE environment experiment: an isolated probe may create collision-free GroundCube tiles and measured building/tree meshes outside conservative lane/actor envelopes on verified flat scenes. Tiles are illustrative scenery, not surveyed terrain, and must not overlap road surfaces. Never change OpenDRIVE, existing collision or actor transforms. Experimental renderer settings and assets require live camera evidence before production enablement.

OpenDRIVE scenery v5: user accepts Low rendering. Built-in dressing may add explicitly illustrative flat surroundings: one collision-free substrate strictly below source surfaces, installed houses and broad trees. Require complete actor paths, scene elevation spread <=0.1 m, bounded region, full asset discs outside every lane plus the existing 10 m apron/5 m clearance, actor corridors and other props. Skip non-flat/oversized scenes. Record deterministic placements, source/runtime hashes, timing and skip reason in visual_surroundings.json. Only owned actors are collision-disabled and cleaned under the endpoint lock. No Town05 geometry, road extension, source/spawn/controller edits, API/schema/UI changes or sensor-equivalence claim. Server quality must be configured explicitly. New jobs only.
OpenDRIVE lighting v6 supersedes v3/v5 sun settings: retain the warm initial map look with sun altitude 10, azimuth 150 and cloudiness 10. Apply the same deterministic lighting before capture and via the source-only ScenarioRunner parser; no delayed switch to the former 60-degree midday preset. Exposure remains common EV9.5 across cameras. Dry review weather, geometry, actors and Town05/admission remain unchanged. Record exact lighting in new-job manifests; old videos remain historical.