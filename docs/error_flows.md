# Luồng lỗi

Nếu người dùng bỏ trống `max_scenes` khi tạo Run qua API, hệ thống dùng mặc định 50; giá trị không phải số nguyên dương vẫn bị từ chối.

ZIP có quá 10.000 mục log: trả 413 `SOURCE_LOG_TOO_LARGE`; không tạo gói thiếu dữ liệu.

Mỗi dòng là một tình huống người dùng gặp. API trả cùng câu ở `error.message`; backend không trả absolute path, token hoặc nội dung PII.

| Tình huống | Mã | HTTP | Câu trên màn | Dữ liệu |
|---|---|---:|---|---|
| Sinh lô biến thể hoặc xem gợi ý lô cho kịch bản `oncoming_intrusion`/`cut_out` | `VARIANT_TYPE_UNSUPPORTED` | 409 | Loại tình huống này chưa hỗ trợ sinh lô biến thể. Hãy tạo từng biến thể. | Không tạo job (R59). |
| Gọi trợ lý tham số LLM cho kịch bản `oncoming_intrusion`/`cut_out` | `ASSIST_TYPE_UNSUPPORTED` | 409 | Trợ lý tham số chưa hỗ trợ loại tình huống này. | Không gọi LLM, không tạo bản ghi (R59). |
| Yêu cầu xem CARLA (`carla` hoặc `carla_opendrive`) cho kịch bản `oncoming_intrusion` | `CARLA_TYPE_UNSUPPORTED` | 409 | Chưa có bản CARLA cho xe ngược chiều lấn làn. Hãy xem 2D hoặc esmini. | Không tạo job (R59). |
| Đăng nhập sai username/password hoặc account bị khóa | `UNAUTHORIZED` | 401 | Tên đăng nhập hoặc mật khẩu không đúng. | Không tạo session; không cho biết tài khoản nào tồn tại |
| Gọi API không có session hợp lệ, session hết hạn/đã thu hồi | `UNAUTHORIZED` | 401 | Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại. | Xóa session cookie phía client |
| Logout thiếu credential hợp lệ, kể cả Bearer không hợp lệ đi cùng cookie còn hiệu lực | `UNAUTHORIZED` | 401 | Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại. | Không thu hồi phiên khác; Bearer được ưu tiên hơn cookie |
| API chưa cấu hình ba mật khẩu bootstrap | `AUTH_NOT_CONFIGURED` | 503 | Máy chủ chưa cấu hình tài khoản đăng nhập. | API không khởi động khi thiếu cấu hình bắt buộc |
| Tắt hết loại tình huống | `NO_EVENT_TYPES` | 400 | Hãy bật ít nhất một loại tình huống. | Không tạo Run |
| Chọn dataset nội bộ nhưng thiếu path | `DATASET_PATH_REQUIRED` | 400 | Hãy nhập thư mục dataset nội bộ. | Không tạo Run |
| Path không nằm trong root được phép hoặc sai định dạng | `DATASET_PATH_INVALID` | 400 | Thư mục dataset không hợp lệ. | Không tạo Run; không trả path đã resolve |
| Người dùng không có quyền đọc dataset nội bộ | `DATASET_ACCESS_DENIED` | 403 | Bạn không có quyền truy cập dataset này. | Không đọc scene, không tạo Run |
| Dataset chưa được xác nhận ẩn danh PII | `PII_NOT_ANONYMIZED` | 409 | Dataset phải được ẩn danh PII trước khi phân tích. | Không đọc scene |
| Run xong, không có event | | | Không thấy tình huống nào trong các loại đã chọn. | Run `succeeded`, `event_count = 0` |
| Màn Sự kiện không có dòng | | | Chưa có tình huống nào. Hãy chạy một lần phân tích mới. | |
| Một scene không đọc được | | | Scene này không đọc được; xem lý do trong chi tiết Run. | Scene `failed`; Run vẫn tiếp tục |
| Run dừng giữa chừng | | | Lần chạy dừng ở bước đang làm. | Run `failed`, lưu `step` cuối |
| Redis không nhận được job | `QUEUE_UNAVAILABLE` | 503 | Chưa thể đưa lần chạy vào hàng đợi. Vui lòng thử lại. | Không để Run ở `queued`; đánh dấu `failed` hoặc rollback |
| Worker/pipeline lỗi hết số lần thử | `PIPELINE_FAILED` | 200 khi đọc Run | Pipeline không hoàn tất lần chạy này. Xem chi tiết lỗi. | Run `failed`, lưu `step`, attempt count và error summary; không retry vô hạn |
| Worker heartbeat quá hạn | `WORKER_STALLED` | 200 khi đọc Run | Lần chạy bị gián đoạn và đang được xử lý lại. | Recovery policy requeue hoặc đánh dấu `failed`; không để `running` vô hạn |
| Chọn `rule_ml` khi máy chủ chưa cấu hình model ML | `ML_MODEL_UNAVAILABLE` | 409 | Máy chủ chưa có model ML. Hãy dùng detector luật. | Không tạo Run |
| File model ML hỏng, sai định dạng hoặc thiếu loại event đã chọn | `PIPELINE_FAILED` | 200 khi đọc Run | Pipeline không hoàn tất lần chạy này. Xem chi tiết lỗi. | Run `failed`, `error_summary` nêu lý do model, không chứa path; không retry |
| Pipeline thật nhận dataset nội bộ chưa đăng ký | `DATASET_ACCESS_DENIED` | 403 | Bạn không có quyền truy cập dataset này. | Không tạo Run (R26b) |
| Thư mục AV2 không tồn tại hoặc không có scenario | `PIPELINE_FAILED` | 200 khi đọc Run | Pipeline không hoàn tất lần chạy này. Xem chi tiết lỗi. | Run `failed`, `error_summary` không chứa path |
| Event không qua Town05 preflight | `TOWN05_INPUT_MISSING` / `TOWN05_COMPILE_FAILED` / `TOWN05_ACTOR_INIT_FAILED` / `TOWN05_RUNTIME_FAILED` | 200 khi đọc Run | Một số tình huống bị loại vì không nạp, khởi tạo hoặc chạy hết preflight trên Town05. | Run vẫn `succeeded`, kể cả loại hết; counts/lý do và log/bằng chứng preflight ghi dưới artifact Run; không tạo Event/Scenario cho ca đó. Init/spawn lỗi không có nghĩa XML sai; không suy đoán nguyên nhân vật lý. Preflight đạt không có nghĩa đã có video hoặc đã kiểm chứng camera/encoder/frame/sync. |
| Chưa bật CARLA cho Run thật | `CARLA_ADMISSION_UNAVAILABLE` | 503 | Pipeline thật cần worker CARLA/ScenarioRunner để preflight Town05. | Không tạo Run, không bypass gate |
| CARLA mất kết nối/sai phiên bản/map, ScenarioRunner lỗi/không khởi chạy hoặc endpoint cần recovery trong preflight | `CARLA_ADMISSION_UNAVAILABLE` | 200 khi đọc Run | Không hoàn tất preflight Town05. Kiểm tra dịch vụ CARLA/worker và chạy lại. | Run `failed`, không công bố Event/Scenario một phần, không tính lỗi dịch vụ là scenario bị loại; cleanup không xác nhận thì endpoint giữ recovery |
| RPC đọc CARLA timeout/mất kết nối trước runner | `CARLA_ADMISSION_UNAVAILABLE` nếu hết lượt | 200 khi đọc Run | Giữ trạng thái đang chạy trong lúc thử lại; hết lượt hiển thị lỗi kết nối worker/CARLA. | Tối đa 3 lần đọc, chờ 0,5/1 giây; ghi operation/attempt/reason trong `carla_rpc.json`. Khôi phục được thì tiếp tục cùng ứng viên; không retry spawn, runner hoặc cleanup, không loại scenario vì lỗi kết nối. |
| ScenarioRunner báo `Not all actors were spawned` rồi treo trong preflight | `TOWN05_ACTOR_INIT_FAILED` | 200 khi đọc Run | Không khởi tạo được Ego/Actor tại vị trí Init trên Town05. | Dừng runner sớm, dọn actor mới của lượt đó kể cả `Bg*`, ghi bằng chứng và loại ứng viên; Run tiếp tục. Lỗi kết nối/thư viện đi kèm hoặc cleanup không xác nhận vẫn làm Run `failed`. |
| Worker không có esmini | | | File kịch bản chưa chạy được vì máy chạy chưa có esmini. | `xml_status` theo XML parser, `sim_status = unknown`, `failure_reason` ghi lý do |
| esmini hết thời gian hoặc không chạy được khi sinh/chạy thử (thiếu `dat2csv`, quá `ESMINI_TIMEOUT_S`) | | 200 (không trả 500) | esmini không chạy xong kịch bản này. | `sim_status = failed` (hết thời gian) hoặc `unknown` (không chạy được công cụ), `failure_reason` là câu ngắn không có path; `.xosc`/`.xodr` đã sinh vẫn được lưu; scenario cũ giữ nguyên file |
| Thiếu tham số để sinh `.xosc` | `TOWN05_INPUT_MISSING` với Run thật mới | | Không sinh được file kịch bản: thiếu tham số đo từ log. | R50 loại ứng viên khỏi Run thật mới, không tạo Event/Scenario; bản ghi cũ giữ nguyên |
| XML không hợp lệ | `XML_INVALID` | 409 | File kịch bản chưa đọc được. | `xml_status = invalid`; sim không passed |
| `logical.json` của scenario thật bị mất hoặc hỏng khi chạy thử | | 200 | Không có dữ liệu kịch bản để chạy thử. | `sim_status = unknown`, `failure_reason` ghi lý do; không đổi `.xosc` |
| Quỹ đạo esmini vi phạm kiểm tra vật lý | | 200 | Mô phỏng có điểm bất hợp lý vật lý. Xem danh sách cảnh báo trước khi gửi duyệt. | `physics_status = warning`, `physics_checks.violations`; vẫn gửi duyệt được (R14a) |
| Mô phỏng chưa đạt | `SIM_NOT_PASSED` | 409 | File kịch bản chưa chạy xong. | `can_submit = false` |
| Vừa sửa Min hoặc Max | `SIM_STALE` | 409 | Khoảng vừa đổi, cần chạy lại trước khi gửi. | `sim_dirty = true`; nút Chạy thử hiện; Gửi duyệt nghỉ |
| Gửi duyệt khi kịch bản không ở Bản nháp hay Yêu cầu sửa (R63) | `INVALID_STATE` | 409 | Kịch bản đang chờ duyệt hoặc đã có quyết định. | Nút Gửi duyệt nghỉ |
| PATCH có trường không hỗ trợ (R63) | lỗi kiểm tra request | 422 | Trường không được sửa qua API này. | Không đổi dữ liệu |
| Video CARLA chưa tới sau 20 s (R63) | — | — | Chưa tải được video CARLA. | Nút **Thử lại** |
| Tạo biến thể từ Run mock/không phải draft hoặc thiếu logical artifact | `MOCK_VARIANT_UNSUPPORTED` / `VARIANT_SOURCE_NOT_DRAFT` / `VARIANT_SOURCE_MISSING` | 409 | Không thể tạo biến thể từ kịch bản này. | Không thay đổi scenario nguồn |
| Giá trị biến thể thiếu, ngoài khoảng hoặc không hợp lệ vật lý | `VARIANT_PARAMETERS_INCOMPLETE` / `VARIANT_VALUE_OUT_OF_RANGE` / `VARIANT_PARAMETERS_INVALID` | 422 | Kiểm tra giá trị tạo và khoảng Min–Max. | Không enqueue job |
| Worker không nhận được yêu cầu sinh biến thể | `VARIANT_QUEUE_UNAVAILABLE` | 503 | Chưa thể đưa yêu cầu sinh kịch bản vào hàng đợi. | Không giữ job queued |
| Lô theo mức nguy hiểm không đủ số biến thể mong muốn, kể cả khi nới tới khoảng bám log (R51), gồm trường hợp 0 | Không phải lỗi | 202 | Tạo được N/M biến thể từ kịch bản gốc. | Enqueue phần đã chọn; `enough = false`, báo từng mức |
| Engineer tick bộ gợi ý nhưng một bộ vi phạm điều kiện cứng hoặc nằm ngoài miền nới khi backend kiểm lại (R52) | Không phải lỗi của cả lô | 202 | Tạo được N/M biến thể từ kịch bản gốc. Bộ bị loại hiện kèm lý do. | Bộ đó vào `rejected`, các bộ khác enqueue |
| Danh sách tick rỗng, quá 50 bộ, hoặc gửi kèm `count`/`constraints` (R52) | Đầu vào sai | 422 | Chọn ít nhất một kịch bản (tối đa 50). | `VARIANT_BATCH_INVALID`, không enqueue |
| Số biến thể ngoài 1–50 (lô có ràng buộc: ngoài 5–10) | `VARIANT_BATCH_INVALID` hoặc lỗi validation | 422 | Kiểm tra số biến thể. | Không enqueue job |
| Broker báo lỗi enqueue sau khi worker đã nhận job | | 202 | Giữ job để client tiếp tục poll. | Không xóa job đã rời `queued` |
| Worker lỗi khi sinh biến thể | Job `failed` | 200 khi đọc job | Không tạo được kịch bản mới; kịch bản nguồn vẫn được giữ nguyên. | Trả lý do ngắn, không tạo Scenario mới, xóa thư mục artifact dở |
| Worker dừng khi job còn `running` mà chưa có Scenario | Job `failed` | 200 khi đọc job | Worker dừng trước khi ghi xong kịch bản mới. Hãy tạo lại. | Worker hàng đợi mặc định khi khởi động lại xóa thư mục dở |
| Submit khi đang chờ/đã chốt | `INVALID_STATE` | 409 | Tình huống này không còn ở bản nháp. | Không đổi trạng thái |
| Engineer quyết định review | `FORBIDDEN_ROLE` | 403 | Bạn đang xem với vai trò kỹ sư. | Không ghi review |
| Reviewer sửa khoảng hoặc submit | `FORBIDDEN_ROLE` | 403 | Bạn đang xem với vai trò người duyệt. | Không sửa scenario |
| Yêu cầu sửa/từ chối nhưng comment trống | `COMMENT_REQUIRED` | 409 | Hãy viết một lời nhắn trước. | Không đổi trạng thái |
| Hết hàng duyệt | | | Bạn đã xem hết. Không còn kịch bản nào đang chờ. | |
| Không có scenario phù hợp bộ lọc thư viện | | | Không có kịch bản phù hợp. | Không hiện link tải |
| Xem mô phỏng khi chưa có quỹ đạo esmini | `NO_TRAJECTORY` | 404 | Chưa có mô phỏng. Bấm Chạy thử trong esmini để xem. | Khung mô phỏng trống |
| Scenario đang có lần mô phỏng khi duyệt | `REVIEW_SIM_BUSY` | 409 | Kịch bản đang có một lần mô phỏng. | UI theo dõi lần chạy đang xử lý |
| Chưa bật worker CARLA | `CARLA_UNAVAILABLE` | 503 | Chưa bật runner CARLA cho hàng duyệt. | Reviewer có thể chọn esmini |
| Worker không kết nối được CARLA | Lý do job dạng text | 200 khi đọc job | Worker không kết nối được máy chủ CARLA đã cấu hình. Kiểm tra `CARLA_HOST`/`CARLA_PORT` và log dịch vụ CARLA. | Giữ job `failed`; hiển thị nút chạy lại CARLA sau khi khắc phục. Không hướng reviewer bật CARLA local. |
| Một góc CARLA không có trong job | `CAMERA_VIEW_NOT_FOUND` | 404 | Góc xem này chưa có trong lần mô phỏng. | Job CARLA mới chỉ thành công khi đủ chase, driver và top; job cũ chỉ có chase. API báo `available_views` để UI chỉ hiện lựa chọn dùng được. Town05 preflight của Run không tạo job/video và không xác nhận camera. |
| CARLA ghi thiếu một góc hoặc đoạn thời gian chung | | 200 khi đọc job | CARLA chưa ghi đủ các góc xem. Chạy lại mô phỏng để thử lại. | Job `failed`; không công bố video một phần hay `manifest.json`; dọn file tạm và giải phóng camera/actor. |
| esmini không mở được preset camera | | | Không mở được viewer esmini. Kiểm tra launcher và phiên bản esmini. | Không thay đổi artifact scenario; preset đầu vào chỉ nhận `chase`, `driver`, `top`. |
| Trình duyệt không kết nối được launcher esmini | | | Mở launcher trên máy đang dùng trình duyệt rồi thử lại. | Reviewer vẫn xem replay 2D được |
| Xem mô phỏng / tải bản làm việc của Run mock | `MOCK_RUN` | 404 | Run mock không có mô phỏng esmini. | Giữ nhãn MOCK |
| Tải file đường không tồn tại | `NO_ROAD_FILE` | 404 | Kịch bản này không có file đường riêng. | |
| Artifact `.xosc`/`.xodr` không tìm thấy trong storage | `ARTIFACT_NOT_FOUND` | 404 | Tệp kịch bản hiện không khả dụng. Hãy báo quản trị viên. | Đánh dấu artifact `missing`; không lộ storage key/path |
| Checksum artifact không khớp | `ARTIFACT_CORRUPT` | 500 | Tệp kịch bản bị lỗi toàn vẹn. Hãy báo quản trị viên. | Đánh dấu artifact `corrupt`; chặn tải/chạy |
| Chưa có nhãn tay | `NO_LABELS` | 200 | Lần chạy này chưa có nhãn tay, nên chưa tính được độ đúng và độ phủ. | `metrics: null` |
| Chưa cấu hình overlap | `OVERLAP_UNSET` | 200 | Chưa đặt ngưỡng chồng thời gian, nên chưa tính được độ đúng và độ phủ. | `metrics: null` |
| Event ngoài năm loại của R5 | `UNSUPPORTED_EVENT_TYPE` | 422/module result | Event này chưa nằm trong phạm vi phiên bản hiện tại. | Không tạo scenario |

Quyền mô phỏng: engineer, reviewer và admin đều được truy cập review-simulations; session không hợp lệ trả 401. Admin có toàn quyền chức năng. Engineer vẫn nhận 403 `FORBIDDEN_ROLE` khi ghi quyết định review; reviewer vẫn nhận 403 khi tạo Run, sửa tham số, tạo biến thể hoặc gửi duyệt.

Video vẫn hiện phong cảnh cũ sau cập nhật runner: không phải lỗi tải cache; artifact của job cũ không bị sửa. Chạy lại CARLA để ghi ba góc với ánh sáng mới.

Không tải được Town05: tăng timeout load map lên 60 giây, rồi xác nhận lại tên bản đồ nếu RPC timeout. Nếu đã ở Town05_Opt thì tiếp tục; không tự chạy trên map khác.

Player chưa tải xong media thì khóa phát/tua/tốc độ. Khi phát lại, về đầu timeline hiện có; lỗi media vẫn hiển thị tại viewer với thao tác tải lại.

Job legacy chỉ có chase tiếp tục xem được; chỉ hiển thị lựa chọn bố cục khi có nhiều góc. Mô tả tiêu đề thu gọn vào tooltip hỗ trợ hover, focus và click.

Mặc định Hàng duyệt chọn CARLA và một góc lớn (chase), các góc phụ nhỏ hơn. Không tự enqueue job khi mở màn hình; không có video thì hiển thị trạng thái và nút chạy. Không đổi API/schema.


Health request thất bại hoặc timeout: mục trạng thái hiển thị API Không xác nhận được kết nối; không quy lỗi cho worker/CARLA. Giữ thông báo lỗi job ngay tại viewer.


Redis health unavailable => unknown. Heartbeat hết hạn => no_heartbeat, không khẳng định worker đã tắt. CARLA RPC timeout => unavailable; CARLA review chưa bật => disabled. Trạng thái probe không thay kết quả job.


CARLA telemetry/reference thiếu hoặc không đủ độ phủ => inconclusive; exception kiểm chứng => error, video vẫn được xem khi render thành công. UI không bật tua lỗi khi chưa xác minh video offset.
Hậu kiểm CARLA: endpoint có owner mất tiến trình phải hiển thị recovery, không tự trao world cho job mới. Job chờ theo lô không áp timeout 5 phút của launcher cũ. Lỗi encode vẫn giữ physics khi có telemetry. Dữ liệu validation thiếu trả inconclusive.

Khởi tạo/listen camera lỗi ở bất kỳ góc nào: stop và destroy mọi camera đã tạo, vẫn dọn runner/actor/settings nếu telemetry hoặc một camera cleanup lỗi. Không xác nhận cleanup thì ghi recovery. Exception admission (kể cả ngoài CarlaReviewError/OSError) hoặc lỗi ghi trạng thái DB vẫn phải nhả advisory lock; lỗi unlock thì loại kết nối khỏi pool. Khi nhường lượt cho review, lần thử admission sau đọc lại owner/state/quota, không dùng dữ liệu trước lần nhường.


| Log ngu?n kh?ng c?, kh?ng ??c ???c ho?c ch?a symbolic link khi t?i ZIP | `SOURCE_LOG_UNAVAILABLE` | 404 | Kh?ng th? ??c th? m?c log ngu?n c?a k?ch b?n. | Ki?m tra dataset ?? ???c mount v?o API. |


Run t?t preflight kh?ng b? ch?n b?i admission. L?i placement/spawn Town05 khi xem CARLA c? th? th? OpenDRIVE m?t l?n sau cleanup; l?i k?t n?i, camera, timeout hay cleanup kh?ng fallback.


- Lỗi trong chế độ `carla_opendrive` (không dựng được world OpenDRIVE, không compile được kịch bản sang OpenSCENARIO 1.0, hoặc ScenarioRunner lỗi) chỉ làm failed job `carla_opendrive` tương ứng, không ảnh hưởng job `carla` (Town05) đã chạy trước đó; người dùng có thể chuyển lại `CARLA (Town05)` bất cứ lúc nào.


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