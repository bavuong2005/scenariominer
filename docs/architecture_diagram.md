# Kiến trúc hệ thống — ScenarioMiner

Form Nạp log và API cùng dùng mặc định 50 cho `max_scenes`; worker đọc giới hạn đã lưu trong Run.

API kiểm soát đường dẫn log bên trong AV2 root và đọc không theo symbolic link; ZIP dùng tệp tạm trên đĩa rồi truyền theo khối, tệp được đóng sau khi phản hồi.

## Chuẩn tài liệu

HTML `ADAS-24_ScenarioMiner_ Wireframe & UI flow.html` là chuẩn cho UI và luồng người dùng. `rules.md`, `data_model.md`, `api.md` và `error_flows.md` là hợp đồng triển khai cho Backend/Frontend. PRD đầy đủ định nghĩa phạm vi MVP. Tài liệu này mô tả cách các module kết nối.

## Phạm vi MVP lấy theo HTML

- Năm tab: Nạp log, Kịch bản (Gốc / Biến thể), Hàng duyệt, Thư viện, Báo cáo; mỗi vai trò chỉ thấy tab của mình (R53).
- Nguồn dữ liệu: Argoverse 2 val/train hoặc dataset nội bộ qua đường dẫn được cấp quyền.
- Năm event type: `cut_in`, `hard_braking`, `pedestrian_crossing`, `oncoming_intrusion` (R57), `cut_out` (R58). Detector `av2-rule-detector` 4.4.0 (R60: người đi bộ phải lên lòng đường, Obstacle cut-out trên hướng chạy của ego; R61: người đi bộ theo đường đi thực tế của xe, phải bước vào đường xe đi; R62: cả người băng qua ngay trước xe đang dừng nhường, khoảng hở ≤ 20 m). Hai loại mới chưa có lô biến thể, trợ lý LLM; `oncoming_intrusion` chưa có bản CARLA (R59).
- Run thật: esmini rồi Town05 fast preflight trước khi lưu; không tạo media ở admission. Hàng duyệt có thể yêu cầu một lần render mới bằng esmini hoặc CARLA.
- CARLA worker kết nối tới máy chủ Unreal Engine qua RPC. Khi dùng `docker-compose.carla.yml`, Compose chạy máy chủ CARLA 0.9.16 với GPU và kết xuất ngoài màn hình. Worker và máy chủ trao đổi qua mạng nội bộ Compose.
- Backend kiểm tra đường dẫn dataset nội bộ và chỉ xử lý dữ liệu đã được phép sử dụng, đã ẩn danh PII.
- Trang đăng nhập xác thực ba tài khoản bootstrap; API phát session opaque lưu hash trong PostgreSQL và đặt cookie HttpOnly. Backend kiểm tra role ở từng route.
- Wrong-way, sweep quy mô lớn, clustering/dedup, LLM và uncertainty calibration nằm ngoài contract MVP hiện tại.

## Hệ thống tổng thể

```mermaid
flowchart TB
    ADM[Admin]
    ENG[Kỹ sư kịch bản]
    REV[Người duyệt]
    UI[HTML UI contract / Frontend<br/>Nạp log · Sự kiện · Hàng duyệt · Thư viện · Báo cáo]
    API[FastAPI<br/>Session auth · RBAC · REST · Run orchestration]
    QUEUE[(Redis<br/>Job queue)]
    WORKER[Worker container<br/>pipeline adapter · retries]
    DB[(PostgreSQL<br/>User · AuthSession · Run · Scene · Event · Scenario · Review · Label)]
    STORE[Persistent artifact store<br/>canonical · xosc · xodr · logs]
    DATA[Argoverse 2 val/train<br/>hoặc dataset nội bộ được cấp quyền]
    PIPE[Pipeline Python package<br/>normalize · detect · parameterize]
    GEN[OpenSCENARIO generator]
    SIM[esmini runner]
    EVAL[Evaluation/report service]

    ADM --> UI
    ENG --> UI
    REV --> UI
    UI <-->|REST /api/v1| API
    API -->|tạo Run + enqueue| QUEUE
    UI -->|tạo biến thể + poll trạng thái| API
    API -->|enqueue variant job| QUEUE
    QUEUE --> WORKER
    WORKER -->|gọi Python interface| PIPE
    WORKER -->|cập nhật tiến độ/kết quả| DB
    DATA --> PIPE
    PIPE --> GEN
    GEN --> STORE
    GEN --> SIM
    SIM --> STORE
    SIM --> DB
    API <--> DB
    API <--> STORE
    DB --> EVAL
    STORE --> EVAL
    EVAL --> API
```

## Tách API và xử lý pipeline

FastAPI không chạy pipeline dài trong HTTP request. `POST /runs` tạo Run ở trạng thái `queued`, đẩy job vào Redis và trả `202` cùng `run_id`. Worker riêng lấy job, gọi pipeline Python qua interface nội bộ (không gọi HTTP vòng về Backend), ghi tiến độ/kết quả và cập nhật PostgreSQL. Frontend polling trạng thái qua API.

Backend và worker dùng chung codebase/Docker image nhưng là hai service/container trong Docker Compose. Redis chỉ giữ hàng đợi, không phải nguồn trạng thái chuẩn; PostgreSQL giữ trạng thái Run. MVP có thể chạy một worker. Nếu job lỗi, cập nhật trạng thái và lỗi; retry chỉ với lỗi tạm thời, có giới hạn số lần và tránh tạo trùng artifact khi chạy lại (idempotency theo `run_id`). Khi worker chết giữa job, job được khôi phục/đưa lại hàng đợi theo cấu hình, còn Run không được để `running` vô hạn.

## Lưu trữ artifacts và vòng đời

MVP lưu file trên persistent volume, tách khỏi source code, container filesystem và thư mục tạm. Cấu hình root qua `SCENARIOMINER_STORAGE_ROOT`; mặc định Linux là `/var/lib/scenariominer/artifacts`, còn Windows dev có thể dùng `D:\ScenarioMinerData\artifacts`. Trong Docker, mount volume bền vững vào root này cho cả API và worker. Restart/recreate backend không được xóa volume.

```text
<storage-root>/
  scenarios/<scenario_id>/scenario.xosc
  scenarios/<scenario_id>/road.xodr       # nếu có
  runs/<run_id>/simulation/                # logs và kết quả mô phỏng
  runs/<run_id>/canonical/                 # trajectory/artifact trung gian cần giữ
```

DB lưu storage key tương đối, kích thước, SHA-256, MIME/type và thời điểm tạo; không phụ thuộc absolute path của máy. API và worker đọc/ghi cùng storage adapter. Backup phải bao gồm cả DB lẫn artifact store; khôi phục DB một mình không khôi phục được file. Có thể thay local persistent volume bằng object storage sau này mà không đổi storage key trong API.

File `.xosc`/`.xodr` gắn với Scenario; log/canonical artifact gắn với Run. Xóa hoặc hết hạn dữ liệu phải đi qua retention job có ghi nhận, không xóa theo vòng đời process/container. File thiếu hoặc checksum sai thì download/validation trả lỗi rõ ràng và đánh dấu artifact lỗi.

Một lần bấm **Chạy pipeline** tạo một Run bất đồng bộ. UI nhận tiến độ năm bước qua API. Sau Run, kỹ sư mở event, chỉnh khoảng nếu cần, bấm **Chạy thử trong esmini** để cập nhật kết quả của scenario đang chọn, rồi gửi duyệt khi đủ điều kiện. Kỹ sư cũng có thể chọn giá trị cụ thể trong Min/Max và enqueue job tạo một scenario biến thể; worker áp giá trị lên bản sao logical data, sinh `.xosc`/`.xodr` và kiểm chứng esmini. UI hiện loading và poll job; scenario nguồn cùng artifacts không đổi. Lô biến thể đi hai bước (R52): `variants/suggest` chạy bộ chọn R51 hoặc R46 trong request, không ghi DB; kỹ sư tick bộ muốn giữ rồi `variants/batch` với `items` kiểm lại từng bộ và enqueue job. Trợ lý LLM (R47) chỉ đề xuất ràng buộc cho bước gợi ý. Reviewer duyệt hoặc phản hồi; thư viện hỗ trợ lọc trạng thái, nhưng chỉ bản đã duyệt và chạy đạt được xuất chính thức.

## Luồng Run

```mermaid
flowchart LR
  A[Nạp nguồn / path] --> B[Đọc và chuẩn hóa]
  B --> C[Tiền xử lý trajectory]
  C --> D[Phát hiện 3 event type]
  D --> E[Trích tham số]
  E --> F[Tạo .xosc]
  F --> H[Chạy esmini]
  H --> G[Town05 fast preflight<br/>cùng compiler/actor/controller/ScenarioRunner]
  G -->|Đạt| I[Lưu Event / Scenario · video chưa tạo]
  G -->|Lỗi scenario| X[Đếm loại + log/bằng chứng Run]
  G -->|Lỗi hạ tầng| Y[Run failed, không công bố một phần]
  I --> S[Engineer submit]
  S --> R[Engineer/reviewer yêu cầu CARLA]
  R --> V[Render 3 camera + telemetry<br/>chỉ job review có yêu cầu]
  S --> J[Reviewer decision]
  J -->|Approve và sim passed| K[Library / official export]
  J -->|Request changes hoặc reject| L[Review history]
```

Admission, review dispatcher và lệnh recovery dùng cùng context manager advisory lock trên một kết nối riêng. `finally` nhả khóa độc lập với transaction trạng thái; nếu unlock lỗi/không được xác nhận, invalidate kết nối để không giữ khóa trong pool. Sau mỗi lần lấy khóa, đọc mới và khóa dòng CarlaEndpoint; chuyển owner/state/quota cùng transaction. Transaction nhường lượt kết thúc trước unlock và không được tái sử dụng snapshot cũ. Camera tạo dở được stop/destroy ngay khi khởi tạo lỗi; cleanup các tài nguyên độc lập, lỗi telemetry không bỏ qua camera/runner/actor/settings.

Vòng chờ preflight đọc phần cuối log có giới hạn để phát hiện lỗi spawn ngay cả khi ScenarioRunner chưa thoát. `Not all actors were spawned` là lỗi khởi tạo ứng viên; dừng tiến trình và dọn toàn bộ actor mới có role Ego/Actor/`Bg*`, giữ actor có trước hoặc ngoài lượt. Chỉ tiếp tục sau cleanup được xác nhận. Lỗi kết nối/thư viện có ưu tiên hạ tầng; timeout không có bằng chứng lỗi ứng viên vẫn dừng Run. Không tạo camera/video hay nới admission gate.

Lớp đọc RPC trước runner thử tối đa 3 lần cho lỗi transport ở version/world/settings/actor; giữ timeout RPC 8 giây, backoff 0,5/1 giây và cùng khóa endpoint. `carla_rpc.json` ghi chẩn đoán có giới hạn, không chứa endpoint hay exception thô. Chỉ retry lệnh đọc; load map và toàn bộ thao tác world/runner/cleanup không được phát lại. Hết lượt vẫn dừng publication bằng lỗi hạ tầng. Trình duyệt từ xa chỉ gọi API, CARLA RPC vẫn từ worker tới cấu hình máy chủ.

## Dữ liệu nội bộ và quyền riêng tư

`Dataset nội bộ (đường dẫn)` là nguồn đầu vào được hỗ trợ. API nhận path tương đối dưới thư mục gốc cấu hình hoặc path tuyệt đối nếu sau khi resolve cả symlink vẫn nằm trong root và khớp registration; backend kiểm tra quyền, license/ủy quyền, trạng thái PII. Không trả path tuyệt đối ra UI/log. Dataset công khai AV2 dùng metadata/license đã cấu hình sẵn; đường dẫn tùy chọn cũng phải nằm trong AV2 root.

## Hợp đồng dữ liệu

Run giữ nguồn/split/path reference, số scene đọc, event types, tiến độ, trạng thái và thời gian. Scene giữ canonical trajectory và thông tin ego/proxy. Event giữ loại, actor IDs, khoảng thời gian, detector/config và tham số có đơn vị. Scenario gốc liên kết một-một với event; biến thể có Event/Scenario riêng, liên kết nguồn, các giá trị đã chọn và artifacts/status kiểm chứng riêng. Chi tiết trường nằm trong `data_model.md`.

## Authentication và vai trò

Khi chưa đăng nhập, frontend chỉ hiển thị trang đăng nhập. API kiểm tra username/password, tạo session server-side 12 giờ và đặt cookie HttpOnly; logout thu hồi session. Ba tài khoản bootstrap (`admin`, `engineer`, `reviewer`) có mật khẩu riêng cấu hình qua môi trường, không có tự đăng ký và không có mật khẩu mặc định trong source.

Frontend lấy danh tính/role từ `GET /auth/me`. Admin được làm mọi thao tác; engineer và reviewer giữ phạm vi quyền hiện tại. Backend cưỡng chế role ở mọi route ghi; UI chỉ phản ánh quyền.

## API

Một lần bấm Chạy pipeline gọi `POST /api/v1/runs`. Event list/detail, validate, submit/review, library search/download và report dùng các route trong `api.md`. Lỗi dùng chung mã và câu chữ trong `error_flows.md`.

## Phần mở rộng

Parameter sweep, clustering/dedup, mô tả LLM, hiệu chuẩn uncertainty và wrong-way chưa thuộc luồng MVP này. Worker riêng cho CARLA nhận một job hàng duyệt qua Redis và kết nối đến CARLA 0.9.16. Trong cùng lượt chạy ScenarioRunner, worker ghi ba camera chase/driver/top, căn theo frame/timestamp mô phỏng, rồi lưu `video.mp4`, `video_driver.mp4`, `video_top.mp4` và `manifest.json` vào thư mục job trên volume chung. API trả video theo `view`; view mặc định chase giữ tương thích với job/client cũ. Hàng duyệt tải các video khả dụng và trình chiếu đồng thời trên cùng timeline. esmini dùng launcher local, nhận preset camera khi mở viewer, còn điều khiển native trong cửa sổ esmini vẫn được giữ.


API ??ng g?i ZIP t? artifact Scenario v? th? m?c log ngu?n x?c ??nh b?i Run/Event; th? m?c dataset ph?i ???c mount ??c ???c v?o API. Thi?u ngu?n tr? l?i thay v? t?o ZIP kh?ng ??y ??.


L?a ch?n preflight theo Run quy?t ??nh worker c? g?i admission; CARLA review c?a Run disabled c? th? th? l?i tr?n OpenDRIVE khi Town05 kh?ng t??ng th?ch v? cleanup ???c x?c nh?n.


- Luồng Hàng duyệt hỗ trợ song song hai chế độ CARLA trên cùng `carla-worker` và khóa `carla_endpoints`: `carla` (`Town05_Opt`) và `carla_opendrive` (`OpenDriveMap` dựng từ `.xodr` thật của kịch bản).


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

## Detector luật nới lỏng + ML (R1a, R25a)

Trong worker, Run `rule_ml` gọi `process_scenario` với `LOOSE_CFG` để tìm ca nghi ngờ, rồi `CandidateModel` (XGBoost, nạp từ `models/event_filter/` mount chỉ đọc) quyết định giữ ca nào trước khi sinh `.xosc`. Các bước sau không đổi. Model huấn luyện ngoài hệ thống bằng `ml_labeling/`.
