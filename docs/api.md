# Hợp đồng API

Tải ZIP trả `413 SOURCE_LOG_TOO_LARGE` nếu log vượt 10.000 mục; ZIP được truyền theo khối từ tệp tạm và không trả gói thiếu log.

Base path: `/api/v1`. JSON. Đăng nhập bằng `POST /auth/login`; API trả cookie `scenariominer_session` HttpOnly chứa session opaque. Backend đọc role `admin`, `engineer` hoặc `reviewer` từ session DB. Không gửi mật khẩu hoặc session token qua URL/localStorage. HTML web hiển thị trang đăng nhập khi chưa có phiên.


`GET /health` trả `status` và `pipeline_mode` (`mock` hoặc `real`) theo cấu hình API runtime. Web dùng endpoint này để hiển thị đúng trạng thái pipeline; nếu không truy cập được API, trạng thái hiển thị là không xác định.

API phản ánh các tab của web. Chế độ Biến thể của tab Kịch bản dùng lại `GET /runs/{id}/events`, lọc scenario có `parent_scenario_id`. Tab ẩn theo vai trò (R53) không đổi quyền của endpoint. Một lần chạy dài được enqueue cho worker và trả `202 Accepted`; Frontend polling bằng `GET /runs/{id}`. Module routes không tạo thêm nút ngoài HTML.

## Xử lý bất đồng bộ

`POST /runs` chỉ xác thực input, tạo Run `queued` trong PostgreSQL và enqueue `run_id` vào Redis; không chạy pipeline trong request. Worker riêng lấy job và gọi Python pipeline interface trong cùng codebase. Worker cập nhật `queued → running → succeeded/failed`, `step`, `progress`, counts, timing và lỗi. Redis là transport queue; PostgreSQL là nguồn trạng thái chính. API/worker chạy container riêng nhưng dùng chung image; worker MVP có thể là một replica.

Worker chọn adapter theo `Run.is_mock` (lấy từ `MOCK_PIPELINE` lúc tạo Run): `MockPipeline` hoặc `RealPipeline`. Mock vào queue mặc định; Run thật vào `carla-review` để có CARLA/ScenarioRunner cùng esmini và dataset. Sau adapter, worker áp R50 bằng Town05 fast preflight cho từng ứng viên rồi mới lưu Event/Scenario của các ca đạt. Preflight tái sử dụng server/map Town05, dùng cùng compiler, actor/init/controller và ScenarioRunner với review; không bật capture camera, ffmpeg, telemetry hoặc physics validation. Không tạo ReviewSimulation hoặc media admission. CARLA video chỉ được tạo sau yêu cầu tường minh qua Hàng duyệt; không tự enqueue khi Run hoàn tất hay khi mở màn hình. Mất dịch vụ CARLA làm Run lỗi, không cho qua gate. `xml_status`, `sim_status`, RMSE của Scenario vẫn lấy từ esmini.

Preflight phát hiện sớm bằng chứng spawn lỗi trong log, gồm `Not all actors were spawned`, dừng runner và dọn actor mới (Ego, Actor, `Bg*`) trước khi tiếp tục. Ứng viên được tính vào `town05_checked_count`/`town05_filtered_count` với lý do `TOWN05_ACTOR_INIT_FAILED`, thay vì chờ timeout rồi báo lỗi dịch vụ. Lỗi kết nối/thư viện, timeout thật hoặc cleanup không xác nhận vẫn làm Run thất bại. Request/response và quyền không đổi.

Worker thử lại tối đa 3 lần các lệnh đọc CARLA trước khi bắt đầu runner nếu RPC timeout/mất kết nối (chờ 0,5 rồi 1 giây). Run vẫn `running` ở bước hiện tại trong lúc thử; không tăng số ứng viên đã kiểm tra cho tới khi có kết quả thật. Hết lượt trả lỗi Run `CARLA_ADMISSION_UNAVAILABLE` như cũ. Chẩn đoán ghi ở `carla_rpc.json` của ứng viên/job, không thêm trường response. Không retry runner hay thao tác thay đổi world; quyền và endpoint CARLA không phụ thuộc máy trình duyệt.

Retry giới hạn cho lỗi tạm thời, với idempotency theo `run_id`; lỗi dữ liệu/validation không retry tự động. Nếu enqueue thất bại, Run không được báo `queued` giả: đánh dấu `failed` với mã lỗi queue hoặc rollback tạo Run. Nếu worker bị dừng giữa chừng, job có thể được nhận lại; API cần cơ chế phát hiện Run treo và đánh dấu/requeue theo policy. Frontend tiếp tục polling `GET /runs/{id}`.

## Nguồn dữ liệu và quyền

`dataset` nhận `av2_val`, `av2_train` hoặc `custom` (dataset nội bộ). Form luôn có trường **Thư mục chứa scenario**; với `custom`, `dataset_path` bắt buộc. Backend chấp nhận path tương đối dưới `INTERNAL_DATA_ROOT` hoặc path tuyệt đối nếu sau khi resolve (kể cả symlink) nó nằm bên trong root này và khớp registration. Với AV2, `dataset_path` có thể để trống để dùng split cấu hình sẵn; nếu có nhập, path cũng phải nằm trong root dữ liệu AV2 được cấu hình.

Khi `MOCK_PIPELINE=false`, `custom` trả `403 DATASET_ACCESS_DENIED` vì chưa có DatasetRegistration (R26b). AV2 để trống path đọc `AV2_DATA_ROOT/val` hoặc `AV2_DATA_ROOT/train`; path nhập thêm có thể trỏ tới thư mục split hoặc một thư mục scenario.

Dataset nội bộ phải được đăng ký với nguồn/ủy quyền, trạng thái ẩn danh PII và danh sách user/group được đọc. Backend xác thực registration này trước khi mở dữ liệu; không dựa vào giá trị do trình duyệt tự khai. Chỉ lưu path tương đối đã chuẩn hóa hoặc opaque `dataset_source_ref`; không trả absolute path ra response, error message hoặc log. HTML không có checkbox xác nhận riêng.

Form không có lựa chọn simulator: esmini kiểm nội dung, CARLA Town05 admission kiểm khả năng render R50; trạng thái mô phỏng của Scenario vẫn là esmini.

## Lưu trữ file sinh ra

`.xosc`, `.xodr` (nếu có), canonical trajectory và simulation logs lưu trong artifact store bền vững. MVP dùng filesystem dưới `SCENARIOMINER_STORAGE_ROOT` trên persistent volume được mount cho cả API và worker; mặc định Linux `/var/lib/scenariominer/artifacts`. Windows dev có thể cấu hình `D:\ScenarioMinerData\artifacts`. Không lưu trong source repo, container writable layer hoặc temp directory.

DB chỉ trả metadata/artifact ID và key nội bộ; API tải file qua storage adapter, không trả đường dẫn filesystem tuyệt đối. Backend restart/redeploy phải giữ file nếu persistent volume còn mount. Vận hành cần backup cả DB lẫn artifact store; object storage có thể thay filesystem sau này mà không đổi contract tải file.

## Lỗi chung

```json
{"error":{"code":"SIM_NOT_PASSED","message":"File kịch bản chưa chạy xong"}}
```

Thông điệp lấy từ `error_flows.md`. HTTP: `202` tác vụ chạy nền; `400` body/input không hợp lệ; `403` thiếu quyền; `404` không có bản ghi/file; `409` sai trạng thái hoặc policy; `422` event type ngoài enum MVP.

## Authentication

Ba tài khoản cố định được bootstrap từ biến môi trường `AUTH_ADMIN_PASSWORD`, `AUTH_ENGINEER_PASSWORD`, `AUTH_REVIEWER_PASSWORD`; tên đăng nhập mặc định lần lượt là `admin`, `engineer`, `reviewer` và có thể đổi qua `AUTH_ADMIN_USERNAME`, `AUTH_ENGINEER_USERNAME`, `AUTH_REVIEWER_USERNAME`. Mật khẩu tối thiểu 12 ký tự. API chỉ lưu scrypt hash. Không có đăng ký công khai; deployment không cấu hình đủ ba mật khẩu sẽ không khởi động API. Đổi mật khẩu tài khoản bootstrap bằng cách cập nhật biến môi trường tương ứng rồi khởi động lại API; khi hash đổi, các session cũ của tài khoản đó bị thu hồi.

Bootstrap an toàn khi nhiều tiến trình khởi động đồng thời: không tạo trùng tài khoản; cập nhật mật khẩu và thu hồi phiên trong cùng transaction. Khởi động lại với cùng mật khẩu giữ nguyên ID, hash và phiên đang dùng.

- `POST /auth/login` nhận `{"username":"...","password":"..."}`. Thành công đặt cookie `scenariominer_session` (HttpOnly, SameSite=Lax, Secure theo `AUTH_COOKIE_SECURE`, hết hạn sau 12 giờ) và trả `{user:{id,username,name,role}}`. Sai username/password hoặc tài khoản bị khóa trả 401 với thông báo chung.
- `GET /auth/me` trả danh tính và role hiện tại; phiên hết hạn/đã thu hồi trả 401.
- `POST /auth/logout` yêu cầu xác thực, chỉ thu hồi session hiện tại có `user_id` khớp người dùng đã xác thực và xóa cookie. Bearer token được ưu tiên hơn cookie, nhất quán với các route được bảo vệ; khi dùng Bearer token, không thu hồi thêm session trong cookie. Credential thiếu, hết hạn hoặc đã thu hồi trả 401 và không thay đổi session khác.
- Cookie chỉ được dùng với các request same-origin `/api/v1`; Next.js proxy giữ cùng origin cho web. `DEMO_AUTH=true` chỉ mở token `demo-engineer`/`demo-reviewer` cho test/dev; Docker Compose mặc định tắt.
- Admin được gọi mọi chức năng engineer/reviewer. Engineer và reviewer giữ quyền như quy tắc R19; backend kiểm role trên mọi route ghi.

## Run — Nạp log

### `POST /runs`

Engineer. Tạo Run và enqueue pipeline 5 bước: chuẩn hóa, tiền xử lý, phát hiện, trích tham số, sinh `.xosc`/chạy esmini/Town05 preflight. Xử lý thật do worker thực hiện sau khi API trả về.

```json
{
  "name": "AV2 validation run 01",
  "dataset": "av2_val",
  "dataset_path": null,
  "max_scenes": 50,
  "event_types": ["cut_in", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out"]
}
```

Dataset nội bộ:

```json
{
  "name": "Internal safety subset",
  "dataset": "custom",
  "dataset_path": "fleet_a/scenarios/q4",
  "max_scenes": 50,
  "event_types": ["cut_in", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out"]
}
```

Trường tùy chọn `detector_baseline`: `"rule"` (luật 4.4.0) hoặc `"rule_ml"` (luật nới lỏng + ML), xem R1a. Bỏ trống: Run thật dùng `"rule_ml"` nếu máy chủ có model, không thì `"rule"`; mock luôn `"rule"`. Chọn `"rule_ml"` khi máy chủ chưa có model trả `409 ML_MODEL_UNAVAILABLE`. `GET /health` trả thêm `candidate_model_available` (bool). Run trả về có `detector_baseline` và `ml_rejected_count`.

`dataset_path` ví dụ là path tương đối dưới `INTERNAL_DATA_ROOT`; path tuyệt đối chỉ được chấp nhận nếu vẫn nằm trong root cho phép. Không nhận path tùy ý trên host. `max_scenes` mặc định 50, phải là số nguyên dương và không có trần cứng. `event_types` phải có ít nhất một trong năm loại: `cut_in`, `hard_braking`, `pedestrian_crossing`, `oncoming_intrusion`, `cut_out`.

`202` trả Run `status=queued`, `step`, `progress`, `scene_count`, `event_count`, `town05_validation_mode` (`preflight`, `render` với Run cũ hoặc null), `town05_status`, `town05_candidate_count`, `town05_checked_count`, `town05_filtered_count` và `town05_filter_reasons` (`{code,message,count}[]`), `geometry_rejected_count` (R55, null với Run cũ). Run thật mới dùng trạng thái `preflight_checking` → `preflight_passed` hoặc `preflight_failed`; `preflight_passed` không biểu thị video đã tạo. Worker sau đó chuyển sang `running`. Client polling `GET /runs/{id}` đến `succeeded`/`failed`; bước `generate_and_sim` còn chạy trong lúc preflight Town05. Event bị gate loại không tạo Event/Scenario và không tính vào `event_count`. Chưa bật runner cho Run thật trả `503 CARLA_ADMISSION_UNAVAILABLE`, không tạo Run.

### `GET /runs` và `GET /runs/{id}`

Lịch sử lần chạy và tiến độ. Detail gồm nguồn dữ liệu đã làm sạch, số scene/event, trạng thái từng bước, error summary và simulator.

### `PATCH /runs/{id}`

Chỉ nhận `notes` cho màn Báo cáo.

### `GET /runs/{id}/events`

Màn Sự kiện. Query: `event_type`, `q` (mã event/scenario). Trả event, scenario (kèm `clip_start`: thời điểm trong log ứng với t = 0 của kịch bản, R63), tham số, `xml_status`, `sim_status`, `sim_dirty`, `can_submit`, `needs_validation`, `failure_reason`, `physics_status` và `physics_checks` (R14a, chỉ cảnh báo), `conflict_level` và `min_ttc` (R51, đo trên quỹ đạo esmini). Biến thể có thêm `parent_scenario_id`, `variant_parameters` và `batch_id`. Scenario còn có `ego_track_id` và `ego_is_proxy` (lấy từ Event, null với Run mock); UI ghi "xe minh họa" khi `ego_is_proxy = true`. Với Run mới, trường Run `town05_validation_mode=preflight` chỉ xác nhận preflight Town05; không có video cho tới khi người dùng yêu cầu job CARLA.

### `GET /events/{id}`

Chi tiết event: `scene_id`, frame/time range, actor IDs, ego/proxy, trajectory reference, detector/version/config và tham số có đơn vị.

## Scenario — chỉnh, validate, gửi duyệt

Video và gói kịch bản demo CARLA được phục vụ như file tĩnh của Next.js tại `/carla-demo/`. Phát demo không gọi API validate.

- `POST /scenarios/{id}/review-simulations` nhận lựa chọn `esmini` (headless) hoặc `carla`. `carla` và `carla_opendrive` với scenario `oncoming_intrusion` trả 409 `CARLA_TYPE_UNSUPPORTED` (R59). Hàng duyệt gọi route này cho CARLA. Lựa chọn esmini đồ họa dùng launcher local và ZIP từ `GET /scenarios/{id}/download`. Lựa chọn 2D đọc route `trajectory` của scenario. POST trả 202 và bản ghi lần chạy.
- `GET /scenarios/{id}/review-simulations/latest` trả lần chạy gần nhất hoặc `null`. `GET /scenarios/{id}/review-simulations/{simulation_id}` trả `id`, `simulator`, `status`, `error` và `available_views` (danh sách view có artifact; `[]` khi chưa thành công). Khi worker mất kết nối CARLA, `error` nêu máy chủ CARLA được cấu hình cho worker và thông tin cần kiểm tra; không giả định CARLA chạy trên máy reviewer.
- `GET /scenarios/{id}/review-simulations/{simulation_id}/trajectory` trả dữ liệu phát lại esmini theo cấu trúc route `trajectory` bên dưới. Đuôi `/video?view=chase|driver|top` trả MP4 CARLA tương ứng. `view` mặc định là `chase` để giữ tương thích với client cũ. Job CARLA cũ chỉ có `video.mp4` tiếp tục phát được ở view `chase`. Các route chỉ phục vụ artifact của lần chạy thành công và view có sẵn. Trình chiếu tải từng view khả dụng từ cùng job và dùng lại video đã tải khi phóng to. Các route review simulation (POST, latest, job, trajectory và video) cho phép cả engineer và reviewer đã xác thực. Quyền ghi quyết định review chỉ dành cho reviewer; điều kiện scenario submitted và kiểm tra artifact không đổi.

Nút phóng to yêu cầu fullscreen trình duyệt ngay trong thao tác người dùng; khi được trình duyệt chấp thuận, viewer phủ toàn màn hình. Nếu bị chặn, khung xem dự phòng phủ viewport và hướng dẫn mở app trong tab riêng. Phím tắt Space, mũi tên trái/phải (mỗi lần 1 giây) và K cùng thao tác đóng viewer chỉ điều khiển phía trình duyệt trên video và `available_views`; chúng không tạo request mới, không đổi quyền reviewer và không thêm trường response.

Lỗi tạo/listen camera vẫn làm job thất bại và dọn toàn bộ camera đã tạo, kể cả khi telemetry lỗi. Admission/dispatcher luôn kết thúc vòng đời khóa endpoint khi thoát; lỗi bất ngờ hoặc cleanup chưa xác nhận không được cấp world cho lượt mới trước recovery. Không đổi request/response, quyền hay cách yêu cầu render.

### `PATCH /scenarios/{id}`

Engineer trên scenario `draft` hoặc `changes_requested`. Chỉ nhận tags và `range_min`/`range_max`; không nhận giá trị `observed`. Trường lạ (ví dụ `parameter_values`) trả 422, không bị bỏ qua (R63). Đổi khoảng đặt `sim_dirty=true` và `physics_status=unknown`; trạng thái `changes_requested` trở lại `draft`.

Form web giữ các chuỗi Min/Max chưa lưu riêng theo scenario để polling không ghi đè dữ liệu đang nhập. Client kiểm tra số hữu hạn và `Min ≤ Max`, rồi chỉ gửi khi người dùng bấm lưu. Đây không phải thay đổi request/response contract. Filter Sự kiện và Thư viện là lọc client-side trên danh sách đã tải, không có phân trang hay filter server mới.

```json
{"tags":["đường cao tốc","nhập làn"],"parameters":[{"key":"initial_gap","range_min":25,"range_max":60}]}
```

### `POST /scenarios/{id}/variants`

Engineer, chỉ với scenario `draft` của Run thật. Nhận `{"values":{"start_time":2.1,...}}`; tập khóa phải khớp các tham số đầu vào mà generator hỗ trợ và giá trị phải nằm trong khoảng policy `variant_bounds.json` (R44) cũng như vượt qua kiểm tra ràng buộc chéo vật lý (`validate_concrete`). Trả `202 {"id":"<job_id>","status":"queued"}`. Nếu broker báo lỗi sau khi worker đã nhận job, API vẫn trả 202 với trạng thái hiện tại và không xóa job. Worker sao chép dữ liệu logic/event nguồn, áp giá trị cụ thể, tạo Scenario/Event riêng với mã hậu tố `-VNN`, sinh `.xosc`/`.xodr` rồi chạy esmini. Scenario nguồn không đổi; variant vẫn được lưu nếu esmini chạy không đạt để kỹ sư xem lỗi.

### `POST /scenarios/{id}/variants/batch`

Scenario loại `oncoming_intrusion` hoặc `cut_out` (R59) → 409 `VARIANT_TYPE_UNSUPPORTED`: chưa có mô hình nhanh R46 cho hai loại này; dùng biến thể đơn lẻ `POST /scenarios/{id}/variants`.

Engineer, chỉ với scenario `draft` của Run thật. Nhận `{"count": 10}`: số biến thể người dùng muốn, `1 ≤ count ≤ 50` (mặc định 10); có `constraints` thì `5 ≤ count ≤ 10`, ngoài khoảng trả `422`. Không có `constraints` thì chọn lô theo mức nguy hiểm (R51): rải ứng viên trong `Min–Max`, nới tới khoảng bám log V1 khi một mức thiếu, lọc bằng điều kiện cứng của mô hình nhanh, chọn theo hạn ngạch 3/3/2/2 của `va_cham`/`nghiem_trong`/`nhe`/`khong` và khử trùng với các biến thể đã có. Mỗi bộ được chọn được enqueue qua `ScenarioVariantJob` (cùng `batch_id`) để sinh `.xosc` và chạy esmini. Biến thể không tự vào lô chạy nền CARLA.

Trả `202`:

```json
{
  "batch_id": "<uuid>", "requested": 10, "accepted_count": 8, "rejected_count": 0, "rejected": [],
  "message": "Tạo được 8/10 biến thể từ kịch bản gốc.",
  "jobs": [{"id": "<job_id>", "status": "queued", "values": {"initial_gap": 12.4},
            "predicted_level": "va_cham", "predicted_min_ttc": 0.0, "widened": false}],
  "selection": {
    "mode": "criticality", "model_version": "…", "ego_synthetic": false,
    "selection_version": "1.0.0", "sampled": 2000, "sampled_widened": 2000, "feasible_count": 1234, "enough": false,
    "rejected_by_reason": {"PROFILE_ACCEL_EXCEEDED": 12},
    "strata": [{"level": "va_cham", "label": "Va chạm", "quota": 3, "selected": 3, "available": 41, "widened": 1}],
    "ranges": {"initial_gap": [8.0, 12.0]}, "widened_ranges": {"initial_gap": [0.0, 24.0]}
  }
}
```

`strata` có đủ bốn mức theo thứ tự `va_cham`, `nghiem_trong`, `nhe`, `khong`; `quota` là hạn ngạch ban đầu, `available` là số ứng viên đạt của mức, `widened` là số bộ đã chọn từ miền nới. `widened_ranges` là null khi không phải nới. Không đủ `count` bộ đạt (kể cả 0 bộ) không phải lỗi: vẫn `202`, `accepted_count < requested`, `enough = false`, `message` cho UI hiện nguyên văn. `message` có ở cả lô có ràng buộc.

Tùy chọn `{"count": 10, "constraints": [{"quantity", "min", "max"}], "relax": ["ACTOR_NOT_AHEAD"]}` (R46, cách A): có `constraints` thì không lấy mẫu phân tầng mà gọi `select_batch` của `param_assist`: rải ngẫu nhiên tối đa 4 000 ứng viên trong `Min–Max`, lọc bằng mô hình nhanh (điều kiện cứng, điều kiện đúng chuẩn trừ mã trong `relax`, ràng buộc) trước esmini, rồi chọn đều `count` bộ theo 5 nấc của đại lượng mục tiêu. Phản hồi có thêm `selection: {target, sampled, feasible_count, enough, rejected_by_reason}`; `accepted_count` có thể nhỏ hơn `count` khi không đủ bộ đạt. `constraints`/`relax` sai danh sách của loại tình huống trả `422 VARIANT_BATCH_INVALID`.

Tùy chọn `{"items": [{"values": {...}}, ...]}` (R52): sinh đúng các bộ engineer đã tick từ `variants/suggest`. 1–50 bộ, không đi cùng `count`/`constraints`/`relax` (`422 VARIANT_BATCH_INVALID`). Mỗi bộ phải có đủ khóa tham số đầu vào (`422 VARIANT_PARAMETERS_INCOMPLETE`). Backend kiểm lại điều kiện cứng R46 trong miền nới R51; bộ không đạt vào `rejected: [{values, reason}]` và không enqueue, bộ đạt enqueue cùng `batch_id`. Mỗi job có `selection = {mode: "picked", model_version, predicted_level, predicted_min_ttc, widened}` do backend tính. Phản hồi có `selection: {mode: "picked"}` và `message` "Tạo được N/M biến thể từ kịch bản gốc." với M là số bộ đã tick.

### `POST /scenarios/{id}/variants/suggest`

Như `variants/batch`: `oncoming_intrusion`, `cut_out` → 409 `VARIANT_TYPE_UNSUPPORTED` (R59).

Engineer, cùng điều kiện nguồn như `variants/batch` (R52). Nhận `{"count": 10}` hoặc `{"count": 8, "constraints": [...], "relax": [...]}`. Không có `constraints`: `1 ≤ count ≤ 50`, chạy bộ chọn R51. Có `constraints`: `1 ≤ count ≤ 10`, chạy R46 cách A. Không tạo job, không ghi DB. Trả `200`:

```json
{
  "mode": "criticality", "requested": 10, "message": "Gợi ý 10/10 kịch bản.",
  "suggestions": [{"values": {"initial_gap": 12.4}, "predicted_level": "va_cham",
                   "predicted_min_ttc": 0.0, "widened": false}],
  "selection": {"enough": true, "strata": [...], "ranges": {...}, "widened_ranges": null}
}
```

`mode` là `criticality` hoặc `constrained`; với `constrained`, `selection` là `{target, sampled, feasible_count, enough, rejected_by_reason}` và mỗi gợi ý có thêm giá trị đại lượng mục tiêu ở `target_value`. Lỗi đầu vào như `variants/batch`.

### `POST /scenarios/{id}/parameter-assist`

Scenario loại `oncoming_intrusion` hoặc `cut_out` → 409 `ASSIST_TYPE_UNSUPPORTED` (R59).

Engineer (và admin), chỉ với scenario `draft` của Run thật có `logical.json` (R47). Nhận `{"prompt": "<câu mục tiêu, 1–500 ký tự>"}`. Gọi Claude đồng bộ trong request (tối đa 45 s), ghi một dòng `ParameterAssist`, trả bản ghi đó: `{id, status, error_code, model, prompt_text, proposal, validation, tool_calls, input_tokens, output_tokens, latency_ms, created_at}`. `proposal` gồm `constraints`, `relax`, `search_ranges`, `range_changes`, `batch_preview`, `explanation`; chỉ là đề xuất, không đổi Scenario. Lỗi LLM (`LLM_UNAVAILABLE`, `LLM_TIMEOUT`, `LLM_ERROR`, `LLM_OUTPUT_INVALID`, `NO_FEASIBLE_POINT`) vẫn trả `200` với `status`/`error_code` tương ứng, vì bản ghi đã lưu. Scenario không đủ điều kiện (loại không hỗ trợ, cut-in không đo được thời gian đổi làn…) trả `409 PARAMETER_ASSIST_NOT_ELIGIBLE`; câu rỗng hoặc dài quá trả `422`.

### `GET /scenarios/{id}/parameter-assist`

Mọi vai trò đã xác thực. Trả tối đa 20 bản ghi `ParameterAssist` gần nhất của scenario, mới nhất trước.

### `GET /scenario-variants/{job_id}`

Mọi vai trò đã xác thực. Trả trạng thái job, `batch_id`, `selection` (R51; null với biến thể đơn lẻ và job cũ) và `scenario` khi tạo xong. `failed` có `error`; `succeeded` có Scenario mới với `parent_scenario_id` và `variant_parameters`, kèm `physics_status`/`physics_checks` (R14a) và `conflict_level`/`min_ttc` (R51) của lần chạy esmini khi sinh biến thể.

### `GET /scenarios/{id}/trajectory`

Mọi vai trò. Quỹ đạo esmini của lần chạy gần nhất để web phát lại 2D: `{scenario_id, event_type, sim_status, ego_is_proxy, ego_track_id, curved, road_geometry, road: {lane_width, lanes_per_side, length}, trajectory: {dt, duration, actor_kind, entities: {Ego, Actor, Bg1..Bg5?: {t, x, y, h, speed}}}, log: {t, rel} | null}`. `road` là đường thẳng mẫu esmini chạy (không phải bản đồ AV2); `log.rel` là vị trí actor so với ego trong log (để chồng lên mô phỏng); `Bg1..Bg5` (nếu có) là các xe nền thật trích từ log (R43). Kịch bản gốc c2 (R55) có thêm `BgPed1..BgPed10` (người đi bộ nền) trong `entities`; tọa độ là tọa độ bản đồ AV2 của `.xodr` (`road_geometry = "av2_c2"`), còn `road` vẫn là đường thẳng mẫu, web vẽ làn thật từ `GET /scenarios/{id}/road`. Chưa có quỹ đạo → 404 `NO_TRAJECTORY`; Run mock → 404 `MOCK_RUN`.

### `GET /scenarios/{id}/road`

Mọi vai trò. Làn của `.xodr` đã lưu cạnh `.xosc`, lấy mẫu thành đa giác để web vẽ (R56): `{lanes: [{road, junction, lane, type, polygon: [[x, y], ...]}]}`, tọa độ cùng khung với `trajectory.entities`. `type` là kiểu làn OpenDRIVE (`driving`, `biking`...). Đọc được hình học `line`, `arc`, `paramPoly3`; road có hình học khác bị bỏ qua. Không có `.xodr` hoặc không đọc được → 404 `NO_ROAD`; Run mock → 404 `MOCK_RUN`.

### `GET /scenarios/{id}/log`

Mọi vai trò. Nội dung `log_tracks.json` của kịch bản gốc c2 (R56): `{dt, duration, entities: {Ego, Actor, Bg*?, BgPed*?: {track_id, kind, t, x, y, h, speed}}, others: [{track_id, object_type, kind, t, x, y, h, speed}], map: {lanes: [{left, right, intersection}], crossings: [polygon]}}`. `kind` là `car`, `pedestrian` hoặc `cyclist`; điểm là `[x, y]`. Không có file (Run cũ, biến thể, scenario đường thẳng) → 404 `NO_LOG`; Run mock → 404 `MOCK_RUN`.

### `POST /scenarios/{id}/validate`

Engineer bấm **Chạy thử trong esmini**. Chạy XML validation và esmini cho scenario đang chọn; đây là validation ban đầu hoặc chạy lại sau khi tham số đổi. Không chạy lại cả Run. Trả `xml_status`, `sim_status`, RMSE dọc/ngang, `physics_status`/`physics_checks` (R14a), `conflict_level`/`min_ttc` (R51), thời gian và log reference. Chỉ khi `valid` + `passed` + `sim_dirty=false` mới bật submit. Run thật chạy esmini trên `.xosc` đã lưu (đổi khoảng min/max không đổi `.xosc`, vì khoảng chỉ dùng cho quét tham số); scenario không có `.xosc` giữ `failure_reason`. esmini hết thời gian hoặc không chạy được không làm request lỗi: trả 202 với `sim_status` `failed`/`unknown` và `failure_reason` ngắn (xem `error_flows.md`). Run mock vẫn gán kết quả mock.

### `POST /scenarios/{id}/submit`

Engineer. Điều kiện: `xml_status=valid`, `sim_status=passed`, `sim_dirty=false`, trạng thái `draft` hoặc `changes_requested` (gửi lại, R63). Lỗi: trạng thái khác → 409 `INVALID_STATE`; XML → `XML_INVALID`; đã sửa khoảng chưa chạy lại → `SIM_STALE`; chưa chạy đạt → `SIM_NOT_PASSED`. `physics_status=warning` không chặn submit (R14a). Lưu `submitted_by`, `submitted_at`.

### `GET /reviews?status=submitted`

Hàng duyệt (nhãn UI: **Chờ duyệt**). Cả hai role có thể đọc; response có `can_decide`. Chỉ reviewer được quyết định.

### `POST /scenarios/{id}/review`

Reviewer; scenario phải `submitted`.

```json
{"decision":"approve","comment":null}
```

`decision`: `approve`, `request_changes`, `reject`. Comment bắt buộc với hai quyết định sau. Mỗi quyết định tạo Review record, không cập nhật đè lịch sử.

## Thư viện

### `GET /library`

Query: `event_type`, `tag`, `q`, `status` (có thể lặp: `draft`, `submitted`, `approved`). Ánh xạ nhãn UI: `draft` = **Bản nháp**, `submitted` = **Chờ duyệt**, `approved` = **Đã duyệt**. Mặc định chọn cả ba như HTML. Kết quả gồm `scene_id`, tags, trạng thái review, `sim_status`, `download_name` và `can_download`.

Chỉ scenario `approved` và `sim_status=passed` có `can_download=true` cho bộ kiểm thử chính thức. Draft/submitted có thể được tra cứu theo bộ lọc nhưng không được xuất chính thức.

### `GET /library/{id}/download`

Tải `{code}.xosc`. Query `file=xodr` chỉ khi có Artifact `.xodr`. Query `file=zip` trả cùng cấu trúc ZIP hai simulator như bản làm việc. Backend kiểm tra trạng thái approved, simulation passed và tệp khả dụng. Tệp thiếu trả `ARTIFACT_NOT_FOUND`.

## Báo cáo

### `GET /scenarios/{id}/download`

Scenario `oncoming_intrusion` (R59): ZIP không có bản CARLA; thư mục `carla/` chỉ có `README.txt` ghi lý do.

Mọi vai trò. **Bản làm việc** ở mọi trạng thái (Run thật). ZIP chứa `esmini/{code}.xosc`, `esmini/straight_road.xodr`, `carla/{code}.xosc`, `carla/straight_road.xodr` và `carla/scenariominer_vehicle_control.py` (controller xe cho ScenarioRunner, R40). Bản CARLA dùng OpenSCENARIO 1.0 và đường OpenDRIVE đi kèm, độc lập với Town05 của video hàng duyệt. Tên file ghi trạng thái. Run mock → 404 `MOCK_RUN`; thiếu artifact → 404 `ARTIFACT_NOT_FOUND`; lỗi chuyển đổi → 422 `CARLA_EXPORT_FAILED`.

### `GET /runs/{id}/report`

Trả thống kê Run (scene/event counts, thời gian xử lý, simulation pass rate, RMSE; R63: pass rate = passed / (passed + failed) trên scenario của Run, RMSE là trung vị, có số kể cả khi `NO_LABELS`), phân bố scenario theo ba event types và ghi chú. Precision/Recall chỉ có khi có nhãn tay và `EVAL_TIME_OVERLAP`. Nhãn hiện có gắn dataset, không gắn Run (R23a), nên endpoint này vẫn trả `NO_LABELS`; precision theo mẫu nằm ở `report/precision_v2.md`.

Khi thiếu nhãn:

```json
{"summary":{"scene_count":500,"event_count":38,"processing_seconds":42.1},"metrics":null,"reason":"NO_LABELS","message":"Lần chạy này chưa có nhãn tay, nên chưa tính được độ đúng và độ phủ."}
```

`GET /runs/{id}/report.csv` xuất bảng TP/FP/FN/Precision/Recall thật của Run.

### `GET /reports/benchmark`

Trả điểm đo từ các Run đã hoàn tất: `scene_count`, `processing_seconds`, `dataset`, `created_at`. Không tạo số benchmark giả để lấp biểu đồ.

## Module routes

Được gọi bởi orchestrator; không phải thao tác riêng trên UI: `POST /imports`, `GET /scenes`, `POST /detections`, `POST /scenarios/from-event/{event_id}`, `POST /scenarios/{id}/generate-xosc`. Detector chỉ trả event theo `data_model.md`; orchestrator gán ID, lưu và tạo scenario.

POST review-simulations tạo job CARLA mới với cảnh ban ngày ít mây và exposure thống nhất giữa các góc. Không đổi request/response; GET video cũ giữ nguyên nội dung. Muốn cập nhật phong cảnh phải chạy job mới.

Job CARLA cho phép tối đa 60 giây cho lệnh đổi Town05_Opt và xác minh lại bản đồ khi RPC tải map báo timeout; request/response không đổi.

Đổi tốc độ phát 0.5×/1×/2× và phát lại không gọi API tạo job; dùng artifact hiện có. Không đổi endpoint hoặc request/response.

Đổi bố cục ba góc hoặc chọn góc chính không gọi API hay tạo job; dùng cùng artifact hiện có.

Mặc định Hàng duyệt chọn CARLA và một góc lớn (chase), các góc phụ nhỏ hơn. Không tự enqueue job khi mở màn hình; không có video thì hiển thị trạng thái và nút chạy. Không đổi API/schema.


Mục Trạng thái hệ thống dùng GET /health hiện có (status, pipeline_mode), kiểm tra HTTP và status=ok. Không thêm endpoint; response này không chứng minh worker hoặc CARLA sẵn sàng.


GET /health/services trả worker {status: responding/no_heartbeat/unknown, checked_at}, carla {status: connected/unavailable/no_heartbeat/disabled/unknown, checked_at}. Đọc heartbeat worker từ Redis, không RPC từ API và không enqueue job. Redis lỗi trả unknown; không lộ endpoint hoặc exception nội bộ. /health giữ nguyên.


GET/POST review-simulations thêm physics_result nullable; status job vẫn phản ánh media. Physics status passed/warning/inconclusive/error độc lập, không đổi quyền. Không enqueue thêm runner; legacy trả null.
## Hậu kiểm tự động
POST review-simulations CARLA trả job queued/running tương thích và nâng priority nếu đã có cùng fingerprint. Run chưa xong giữ queued. GET /runs/{id}/carla-progress trả eligible, skipped, queued, running, completed, media_ready, not_requested và validation breakdown. Với Run `town05_validation_mode=preflight`, scenario chưa có job được tính vào `not_requested`, không tự enqueue; worker chỉ tạo render khi engineer/reviewer POST yêu cầu. POST `/scenarios/{id}/review-simulations/{job_id}/rescore` chấm lại telemetry và giữ lịch sử, engineer/reviewer. GET trạng thái không tạo job.


C? hai endpoint t?i ZIP k?m th? m?c log ngu?n t?i g?c ZIP, gi? nguy?n t?n scene v? c?c t?p b?n trong. Kh?ng ??c ???c ngu?n ho?c g?p symbolic link tr? 404 `SOURCE_LOG_UNAVAILABLE`; kh?ng tr? ZIP thi?u log.


POST /runs nh?n `preflight_enabled` boolean, m?c ??nh false; GET Run tr? `town05_validation_mode`. Ch? ?? disabled kh?ng y?u c?u CARLA khi t?o Run. Video CARLA fallback OpenDRIVE khi l?i t??ng th?ch Town05, manifest cho bi?t b?n ?? th?c t?.


- `POST /scenarios/{id}/review-simulations` nhận `simulator` là `esmini`, `carla` (Town05) hoặc `carla_opendrive` (OpenDRIVE nguồn của kịch bản).
- `GET /scenarios/{id}/review-simulations/latest` hỗ trợ thêm query tùy chọn `simulator=esmini|carla|carla_opendrive` để đọc riêng job gần nhất của từng chế độ; bỏ trống giữ hành vi cũ. Route `/video` và `/rescore` phục vụ cho cả `carla` và `carla_opendrive`.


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