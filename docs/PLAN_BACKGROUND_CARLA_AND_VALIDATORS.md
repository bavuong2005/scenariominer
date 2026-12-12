# Kế hoạch: CARLA nền ưu tiên lượt xem và ba lớp validator

Ngày 2026-11-29. Tài liệu giải thích đề xuất của nhóm, đối chiếu code trong working tree và lập kế hoạch thực thi. **Chưa triển khai hàng đợi nền hay V1/V2 mới trong lượt viết tài liệu này.** Các quyết định đề xuất dưới đây cần trở thành contract trước khi code.

> **Bổ sung 2026-11-30:** xem **mục 14** về phương án tự quay video cho mọi kịch bản đủ điều kiện, sau khi giai đoạn esmini của Run kết thúc. Giữ nguyên mục 1–13 để bảo toàn lập luận và phương án trước. Khi lập kế hoạch triển khai theo yêu cầu mới, mục 14 được ưu tiên tại những điểm xung đột: lượt CARLA tự động có render, dùng một lượt để thu cả video và telemetry, và ưu tiên theo yêu cầu người dùng thay vì chỉ theo loại render/validate. Đây là cập nhật kế hoạch, chưa phải tính năng đã triển khai.

## 1. Hiểu đúng đề xuất trong vài câu

> Mỗi kịch bản cụ thể sinh được và chạy esmini đạt sẽ có một yêu cầu kiểm chứng CARLA nền. Lượt nền không quay video, chỉ thực thi và ghi dữ liệu để kiểm tra vật lý. Người dùng muốn xem kịch bản nào thì tạo lượt quay ba góc cho kịch bản đó, có ưu tiên cao hơn các lượt nền đang chờ. Với một CARLA server, hoàn tất lượt đang chạy rồi mới chuyển sang lượt xem; sau đó tiếp tục xử lý nền.
>
> Trước mô phỏng, kiểm hai tầng: miền tham số của Logical Scenario có hợp lệ không (V1), và bộ giá trị cụ thể đã chọn có hợp lệ khi kết hợp với nhau không (V2). Sau mô phỏng, kiểm chuyển động thực hiện được và sai lệch tham chiếu (V3).

Ý tưởng hợp lý: phát hiện sớm lỗi rẻ, dùng tài nguyên mô phỏng cho ca đủ điều kiện, đồng thời không để công việc hàng loạt làm reviewer phải chờ hết hàng đợi. Tuy nhiên cần sửa cách đếm, phân biệt chạy không render với không hiện cửa sổ, và thiết kế quyền sở hữu CARLA server.

## 2. “100 log đều đã qua esmini” có đúng không?

**Chưa đúng nếu hiểu một log tương ứng đúng một lượt mô phỏng.**

Code hiện tại trong [`pipeline.py`](../apps/api/scenariominer/pipeline.py), `RealPipeline.run`:

1. Đọc từng scene AV2, gọi detector để tìm sự kiện.
2. `plausibility` lọc một số ứng viên; trích logical data và có thể lọc ML nếu Run chọn baseline đó.
3. Với từng event còn lại, gọi `_generate`.
4. `_generate` chỉ sinh/chạy nếu có logical data và đủ tham số; gọi `generate_and_simulate` trong [`generate.py`](../apps/api/scenariominer/pipeline_core/generate.py).
5. esmini thiếu, timeout, sinh XML lỗi hoặc không chạy đủ thời lượng thì không được ghi `sim_status=passed`. Run mock không phải kiểm chứng simulator thật.

Vì vậy:

```text
100 scene AV2
  ├─ một số không có event
  ├─ một số có nhiều event
  ├─ một số đọc lỗi / bị lọc / thiếu tham số
  └─ N concrete scenario sinh được → N lượt thử esmini ban đầu
                                    └─ M lượt đạt → M ứng viên CARLA nền
```

`N`, `M` không mặc định bằng 100, và `M ≤ N`. Chạy lại hoặc tạo biến thể còn sinh thêm lượt thử. UI phải đếm riêng scene đầu vào, event, kịch bản, lượt thử và kết quả đạt.

**Xác nhận:** luồng Run thật đã tự sinh kịch bản và thử esmini theo từng event đủ điều kiện. **Chưa có:** Run tự enqueue CARLA nền cho toàn bộ kịch bản đạt. Working tree có MVP physics trong job CARLA quay video chủ động, chưa có dispatcher nền.

## 3. Headless nghĩa là gì ở đây?

| Chế độ | Có dựng hình không? | Có video ba góc không? | Dùng cho |
|---|---|---|---|
| Không kết xuất (`no_rendering_mode`) | Tắt phần graphics | Không tạo camera/video trong lượt này | Kiểm vật lý nền |
| Render off-screen | Vẫn render, chỉ không hiện cửa sổ desktop | Có thể ghi camera | Quay video phía server cho web |
| Có cửa sổ desktop | Vẫn render | Có thể ghi camera | Debug trực tiếp trên máy |

Theo [tài liệu CARLA 0.9.16](https://carla.readthedocs.io/en/0.9.16/adv_rendering_options/), off-screen khác no-rendering; no-rendering bỏ dựng hình và camera/GPU sensor không cung cấp dữ liệu hình như chế độ render. Mục tiêu đề xuất là **không render và không gắn camera** cho lượt nền. Vẫn phải chạy dynamics, controller và thu telemetry.

Đừng chỉ ẩn cửa sổ rồi cho rằng đã tiết kiệm toàn bộ graphics. Tốc độ tăng thực tế cần benchmark trên máy của nhóm; không hứa một ca chạy nhanh hơn bao nhiêu lần. Cần kiểm lại hành vi trên đúng binary CARLA 0.9.16 đang dùng.

Server cần được khởi động theo cách có thể bật render lại cho lượt quay. Không mặc định dùng một chế độ khởi động tắt hẳn graphics như `-nullrhi` cho server dùng chung rồi kỳ vọng bật camera bằng một thuộc tính runtime. Nếu dùng cấu hình đó, phải thử khả năng chuyển hoặc tách server.

## 4. Ví dụ đang xử lý ca 50, người dùng muốn xem ca 100

Giả sử đây là **100 kịch bản đủ điều kiện**, không phải 100 log:

```text
Đang chạy: background 50
Chờ nền:  51, 52, …, 100
Người dùng yêu cầu: render 100

Hoàn tất background 50
→ dọn actor/sensor, lưu kết quả, trả world về trạng thái an toàn
→ chạy render 100, ghi ba góc + telemetry
→ xử lý hàng nền tiếp theo: 51, 52, …
```

Đó là cách hiểu nên dùng cho MVP. “Ưu tiên” **không phải cắt ngang frame hiện tại**. Cắt rồi tiếp tục chính xác ở tick cũ đòi lưu đầy đủ trạng thái mô phỏng/controller, hiện chưa có.

Các điểm cần bổ sung:

- Nếu 50 treo thì timeout, cleanup và recovery; không bắt lượt xem chờ vô hạn.
- Nếu người dùng yêu cầu ngay ca đang chạy nền, MVP vẫn chờ lượt đó hoàn tất rồi chạy lại với camera. Không gắn camera giữa chừng và gọi đó là video đủ kịch bản.
- Nếu 100 chưa có kịch bản/esmini chưa đạt thì báo chưa đủ điều kiện, không nhảy thẳng qua các validator.
- Có video đúng phiên bản thì phát artifact ngay, không cần xếp job mới; “Chạy lại” là yêu cầu riêng.
- Nếu render 100 đã cung cấp kiểm chứng tương đương lượt nền 100, đánh dấu yêu cầu nền đó đã được đáp ứng, tránh chạy lại khi tới cuối hàng. Chỉ tái sử dụng khi fingerprint cấu hình khớp và dữ liệu đủ; không chỉ dựa vào cùng scenario ID.
- Nhiều người bấm xem cùng ca: gắn cùng job đang hoạt động phù hợp, không tạo hàng loạt bản sao.
- Lượt xem luôn được ưu tiên kế tiếp khi vừa tới; thêm aging/quota để chuỗi yêu cầu xem kéo dài không làm công việc nền bị bỏ đói. Quy tắc fairness cụ thể phải cấu hình và test.

Nếu cần gần như xem ngay dù lượt 50 còn lâu, phương án sau này là **CARLA server thứ hai** dành riêng cho review. Đổi lại cần thêm tài nguyên và lịch điều phối; không giải quyết bằng cách tăng concurrency trên cùng một world.

## 5. Logical, Concrete và ba validator

### 5.1. Logical và Concrete

- **Logical Scenario:** mô tả họ tình huống với miền giá trị và ràng buộc. Ví dụ tốc độ người đi bộ trong một khoảng, thời gian băng qua trong một khoảng, các giá trị phải thỏa quan hệ.
- **Concrete Scenario:** một bộ số đã chọn để thực thi. Ví dụ tốc độ 1,5 m/s, thời gian băng qua 4 s, bắt đầu tại 2 s.

Code hiện dùng tên `logical` cho cả cấu trúc có nhiều giá trị số lấy từ log và dữ liệu generator. Không nên hiểu tên file/biến đó là mô hình Logical Scenario đầy đủ theo nghĩa miền tham số. Plan phải thêm ràng buộc và provenance rõ ràng, không chỉ đổi tên.

### 5.2. V1 — miền tham số và dữ liệu đầu vào hợp lệ không?

V1 kiểm tra trước khi chấp nhận một miền Logical Scenario:

- Đủ trường bắt buộc theo loại tình huống, đúng kiểu/đơn vị, số hữu hạn; không dùng 0 thay cho thiếu dữ liệu.
- Min không lớn hơn Max, thời lượng dương, thời điểm không âm, miền nằm trong giới hạn được cấu hình cho actor/event.
- Những giả định đặc biệt được gắn nhãn, ví dụ ego minh họa; không biến giả định thành giá trị quan sát.
- Miền và các ràng buộc có ít nhất một nghiệm khả thi; kiểm đầy đủ mọi quan hệ trong miền là việc khác với kiểm từng cận.

Ví dụ tốc độ người đi bộ **100 m/s** phải bị ngăn tại chỗ nhập và backend theo policy miền giá trị đã chốt. Không cần đợi simulator mới biết không phù hợp với miền đi bộ mà hệ thống hỗ trợ. Ngưỡng vận tốc cụ thể phải version hóa và giải thích; không lấy một con số của validator sau mô phỏng áp vào mọi ngữ cảnh một cách máy móc.

V1 không chỉ chạy khi người dùng tune: cũng chạy trên miền được tạo từ log, lúc sửa Min/Max, và trước khi dùng template/miền cũ với policy mới. Dữ liệu gốc từ log vẫn giữ nguyên để truy vết, kể cả khi ngoài miền; không sửa `observed` thành số hợp lệ giả.

Lưu ý: khoảng A và khoảng B có một số tổ hợp không hợp lệ chưa chắc phải loại cả Logical Scenario. Có thể giữ miền cùng ràng buộc, rồi V2 chỉ cho chọn các điểm thỏa ràng buộc.

### 5.3. V2 — bộ số cụ thể có hợp lệ khi đi cùng nhau không?

V2 chạy **sau khi đã chọn số cụ thể, trước sinh `.xosc` và gọi simulator**, cho cả scenario gốc lẫn từng biến thể.

Ví dụ minh họa (không phải bộ cận hiện hành đã chốt):

```text
Miền: tốc độ trước 0–20 m/s, sau 0–20 m/s, thời gian phanh 0,1–5 s.
Concrete A: trước 12, sau 4, thời gian 2   → giảm tốc trung bình 4 m/s².
Concrete B: trước 12, sau 4, thời gian 0,2 → giảm tốc trung bình 40 m/s².
```

Cả hai nằm trong từng khoảng riêng lẻ. V2 mới phát hiện B không phù hợp với mô hình phanh hữu hạn đã chọn. Với policy giới hạn giảm tốc 8 m/s² trong mô hình hiện tại, B phải bị từ chối trước mô phỏng; mức cảnh báo hay chặn với các trường hợp sát ngưỡng cần nhóm chốt.

| Loại | Ví dụ quan hệ V2 |
|---|---|
| Phanh gấp | `v_after ≤ v_before`, thời lượng dương, `(v_before-v_after)/duration` phù hợp miền giảm tốc đã chọn. |
| Cut-in | Dịch ngang, thời lượng đổi làn, tốc độ và profile chuyển làn kết hợp không đòi động học vượt policy; công thức phải dựa đúng dạng profile của generator. |
| Người đi bộ | Tốc độ × thời lượng và đường đi đủ để thực hiện hành động; profile, thời điểm xuất phát và cửa sổ mô phỏng không mâu thuẫn. Không ép mọi pedestrian crossing phải va chạm ego. |
| Chung | Concrete nằm trong miền đã lưu, actor/map hỗ trợ, profile có thời gian tăng và giá trị hữu hạn, hành động không nằm ngoài thời lượng đã định mà không có chủ đích. |

Nếu generator tự kéo dài thời lượng hoặc đường đi, hãy coi đó là bước resolve concrete có quy tắc: lưu giá trị đã resolve và kiểm lại trước xuất, thay vì UI hiển thị một bộ số nhưng simulator chạy bộ khác.

V2 là phép kiểm trên tham số và mô hình dựng, **không phải chạy esmini**. XML/XSD hợp lệ là một lớp kỹ thuật bổ sung, cũng không thay được V2.

V2 vẫn phải kiểm lại các điều kiện đơn trường trên bộ số đã resolve; không bỏ qua chỉ vì miền từng qua V1. API cũ, dữ liệu legacy hoặc policy thay đổi có thể đưa vào một bộ số ngoài miền. Ngoài ra, **Validator 1/2 không phải Baseline 1/2**: baseline là lựa chọn detector luật hoặc luật + ML; validator là các tầng kiểm hợp lệ sau/trước những bước tương ứng.

### 5.4. V3 — chuyển động thực hiện được có hợp lý không?

V3 xem kết quả **sau khi chạy**:

- esmini: kịch bản thực thi thành quỹ đạo nào, có bước nhảy/gia tốc/va chạm theo giả định kiểm tra không?
- CARLA: xe/controller thực hiện ra sao; lệch reference thế nào, có lỗi điều khiển, spawn hoặc thiếu bằng chứng không?

esmini là reference, không phải ground truth vật lý. CARLA hoàn thành một lượt không chứng minh mọi kiểm tra đều đạt. Lỗi hạ tầng, thiếu dữ liệu và vi phạm vật lý phải là các kết quả khác nhau.

Không tự loại mọi va chạm: nhiều tình huống ADAS đáng giữ chính vì có va chạm/nguy cơ. Với ego minh họa phải nói rõ đó không nhất thiết là va chạm trong log thật.

### 5.5. Code hiện có đến đâu?

| Vùng | Đã có | Còn thiếu so với đề xuất |
|---|---|---|
| V1 sơ khai | `logical.py:plausibility` lọc một số event phanh có gia tốc bất hợp lý; generator kiểm thiếu tham số. Có kiểm cấu trúc khoảng ở các đường nhập. | Validator miền thống nhất, giới hạn theo actor, ràng buộc, phiên bản, lưu chi tiết ứng viên bị loại. Không thể gọi hiện tại là V1 đầy đủ. |
| V2 sơ khai | `main.py:create_scenario_variant` kiểm giá trị trong Min/Max; `variants.py:apply_parameter_values` kiểm hữu hạn, dấu, thời lượng và quan hệ trước/sau phanh. | Kiểm kết hợp động học đầy đủ, dùng chung cho gốc/biến thể, ràng buộc profile và kết quả resolve. Không phải “chưa có bất kỳ kiểm tra nào”. |
| V3 esmini | `generate.py` gọi `check_trajectory`, lưu cảnh báo Scenario; không chặn submit theo contract hiện tại. | Độ phủ/phiên bản rõ hơn và phân loại chính sách chặn nếu nhóm chọn. |
| V3 CARLA | CLI có `check_carla`; working tree đang có MVP thu telemetry trong job video và trả kết quả riêng. | Chạy nền tự động, dispatcher ưu tiên, đủ kiểm chứng live, đồng bộ timeline video. MVP telemetry chưa nghiệm thu trên server thật. |

Nguồn: [`pipeline.py`](../apps/api/scenariominer/pipeline.py), [`logical.py`](../apps/api/scenariominer/pipeline_core/logical.py), [`variants.py`](../apps/api/scenariominer/pipeline_core/variants.py), [`main.py`](../apps/api/scenariominer/main.py), [`review_physics.py`](../apps/api/scenariominer/pipeline_core/review_physics.py). File cuối đang là thay đổi chưa commit tại thời điểm viết.

## 6. Kiến trúc đề xuất: tách Run khỏi hậu kiểm CARLA

```text
Log → detect → trích miền Logical → V1
                                   ↓
                     chọn / resolve Concrete → V2
                                   ↓
                        sinh XOSC → esmini → V3-esmini
                                   ↓
                    lưu Scenario + yêu cầu hậu kiểm (bền vững)
                                   ↓
                    Run hoàn tất phần xử lý cơ bản

Yêu cầu hậu kiểm nền ───┐
Yêu cầu quay video ─────┴→ dispatcher ưu tiên → một chủ sở hữu CARLA endpoint
                                                ├─ validate: telemetry, không camera
                                                └─ render: telemetry + ba camera
```

Đề xuất enqueue khi Scenario/artifact đã commit, không chờ HTTP request và không bắt Run chờ CARLA xong. Một đợt Run kết thúc có thể tạo hàng loạt yêu cầu nền, nhưng phải làm bằng outbox/reconciler để không mất job giữa commit và enqueue. Có thể lên lịch dần từng Scenario đã lưu về sau; MVP chốt lịch khi Run hoàn tất để dễ đối chiếu.

Định nghĩa rõ “tất cả”: mọi concrete của Run thật đủ điều kiện, gồm biến thể mới; không phải log không có event, mock, hoặc ca không sinh/chạy esmini được. Kịch bản chưa đủ điều kiện được ghi `skipped` cùng lý do, không biến thành CARLA passed.

Cảnh báo V3-esmini hiện không chặn: MVP vẫn giữ hành vi đó. Một policy mới muốn bỏ qua CARLA vì reference sai nghiêm trọng phải được nhóm chốt riêng, không âm thầm thêm điều kiện bằng `physics_status != passed`.

## 7. Điều phối một CARLA server: không chỉ thêm hai queue

Hiện `carla-worker` nhận queue `carla-review`, concurrency 1, prefetch 1. Những cấu hình này chưa tạo scheduler ưu tiên có thể kiểm chứng, và không ngăn một worker khác hoặc script tay cùng thay world.

Theo [tài liệu routing Celery](https://docs.celeryq.dev/en/stable/userguide/routing.html#redis-message-priorities), priority của Redis transport là mô phỏng qua nhiều list và có tính xấp xỉ. Không dựa riêng vào con số `priority` hoặc thứ tự `-Q` để hứa đúng thứ tự xem/nền.

Đề xuất một **dispatcher dùng PostgreSQL làm nguồn trạng thái**:

1. Lưu yêu cầu validate/render ở DB; Celery chỉ gửi tín hiệu đánh thức dispatcher, không đẩy trước hàng trăm simulation task tới worker.
2. Dispatcher chỉ cấp tối đa một lượt cho một endpoint. Ở ranh giới job, chọn yêu cầu render đang chờ trước, rồi validate theo thời điểm/aging.
3. Claim job và lease của endpoint trong transaction; tạo attempt ID và fencing token. Có heartbeat riêng cho attempt/lease, không lấy heartbeat tiến trình chung làm bằng chứng tiến độ.
4. Runner load đúng map, đặt chế độ render, chạy ScenarioRunner và ghi dữ liệu; luôn cleanup/restore settings trước khi trả endpoint.
5. Chỉ attempt còn quyền sở hữu mới publish artifact và cập nhật kết quả; stale attempt không được ghi đè kết quả mới.
6. Lease hết hạn **không tự đủ để giao world cho tiến trình khác**: phải xác nhận runner cũ đã dừng hoặc restart endpoint theo quy trình recovery. Fencing bảo vệ DB/artifact, không tự ngăn actor cũ tiếp tục điều khiển CARLA.
7. Script thử nghiệm tay phải qua cùng cơ chế claim hoặc chỉ dùng server riêng. Quy tắc một chủ sở hữu cần bao trùm cả job nền và video.

MVP không hỗ trợ resume giữa kịch bản, chỉ tiếp tục danh sách job. Hủy nền đang chạy chỉ là hành động có cleanup và retry từ đầu, không phải pause/resume physics.

Phác thảo hành vi dispatcher (không phải code production):

```text
khi endpoint sẵn sàng và không có attempt đang sở hữu:
    trong transaction:
        chọn render đang chờ theo FIFO, trừ khi tới lượt nền theo fairness
        nếu không có render: chọn validate cũ nhất đủ điều kiện
        kiểm lại revision, eligibility, dedup và trạng thái cancelled
        claim task + endpoint lease + attempt token
    chạy đúng một task
    publish kết quả nếu token vẫn hợp lệ
    cleanup/restore hoặc chuyển endpoint sang recovery nếu chưa dọn được
    chọn task tiếp theo; không nhận trước cả batch
```

Mất quyền sở hữu phải ngừng runner theo cơ chế được giám sát, không chỉ bỏ cập nhật DB rồi để tiến trình cũ tiếp tục thao tác world.

## 8. Mô hình dữ liệu và API dự kiến

Tên sau là đề xuất để implementer có điểm bám, không bắt buộc giữ nguyên tên.

### 8.1. Đối tượng lưu trữ

- `ValidationResult`: scenario/revision, layer `logical|concrete|execution`, runner nếu có, validator/version, policy version, status, checks, metrics, coverage, lý do; bất biến theo attempt.
- `CarlaTask`: scenario revision, purpose `validate|render`, fingerprint, trạng thái, thời gian yêu cầu, attempt, retry count, mã lỗi; liên kết kết quả và media khi có.
- `CarlaEndpointLease`: endpoint ID nội bộ, owner/attempt, expiry, fencing token và trạng thái recovery. Không gửi địa chỉ nội bộ cho UI.
- `ValidationOutbox`: yêu cầu hậu kiểm được commit cùng dữ liệu cần hậu kiểm; reconciler đẩy lại yêu cầu chưa gửi.
- Mỗi job giữ source checksum, reference checksum, phiên bản adapter/controller/simulator, map, cấu hình xe/dynamics, bước thời gian, seed, validator và policy. Phân biệt fingerprint thực thi với fingerprint đánh giá: đổi ngưỡng có thể chấm lại telemetry cũ, không mặc định phải chạy simulator lại.

Đừng nhét toàn bộ tiến độ vào `Scenario.status` hoặc `Run.status`. Không dùng một cột `passed` chung cho XML, esmini, CARLA, vật lý và quyết định người duyệt.

Tận dụng `ReviewSimulation`/media API cho tương thích UI cũ; có thể liên kết tới `CarlaTask` render thay vì xóa bảng/endpoint cũ ngay. Kết quả nền độc lập với việc scenario còn ở `submitted`: worker hiện chỉ nhận review job nếu submitted, nên không tái sử dụng nguyên task đó cho hậu kiểm draft.

### 8.2. Hợp đồng API

- API Run giữ ngữ nghĩa hoàn tất xử lý cơ bản; trả riêng tổng hậu kiểm `eligible/queued/running/completed/warning/inconclusive/error/skipped`.
- Tạo biến thể: V1/V2 báo lỗi rõ trước enqueue nếu xác định được; worker revalidate snapshot sau claim để chống race/thay policy.
- Xem validation theo scenario revision và layer; lịch sử attempt không bị mất khi retry.
- Yêu cầu render trả job/reused media cùng lớp ưu tiên; client không được tự đặt độ ưu tiên tùy ý.
- Retry/cancel hậu kiểm theo quyền rõ ràng; engineer và reviewer vẫn xem/chạy review, chỉ reviewer ghi quyết định. Không thêm API cho client điều khiển world trực tiếp.
- `GET` trạng thái hoặc mở tab không tạo render job mới. Tự chạy nền là trigger phía backend, không phải polling của trình duyệt.

### 8.3. Trạng thái

Tách hai nhóm:

```text
Task: queued → running → succeeded | failed | cancelled | superseded
Validation: not_run | passed | warning | invalid | inconclusive | error | skipped
```

`invalid` dùng khi đã có bằng chứng không thỏa hard rule, `error` là không thực hiện được kiểm tra, `inconclusive` là bằng chứng chưa đủ. Task succeeded vẫn có thể cho validation warning. Chính sách cảnh báo/chặn là lớp riêng, không gộp vào tiến trình task.

## 9. UI đề xuất

### Nạp log

Sau khi Run xong, thay vì giữ progress pipeline chạy vô hạn:

```text
Xử lý log: Hoàn tất · 100 scene · 137 kịch bản
Hậu kiểm CARLA: 48/120 đủ điều kiện đã xử lý · 1 đang chạy · 71 đang chờ
```

Đây chỉ là ví dụ số. `processed` phải được định nghĩa và chia breakdown: passed, warning, inconclusive, lỗi; không hiển thị “48 đạt” nếu 48 chỉ là đã chạy xong. Mẫu số eligible được chốt cho Run gốc; biến thể hiển thị riêng hoặc tăng theo quy tắc được ghi rõ.

### Sự kiện

- Lỗi V1 ở ngay trường Min/Max hoặc trong khung “Miền tham số”; lỗi V2 ở form bộ số tạo biến thể, có công thức và giá trị liên quan.
- Một mục thu gọn “Kiểm chứng” có ba hàng: Miền tham số / Bộ giá trị / Mô phỏng. Hàng mô phỏng tách esmini và CARLA.
- Kịch bản bị loại vẫn tra cứu được nguyên nhân; không âm thầm biến mất như bộ đếm dropped hiện tại.
- Các nút “Lưu khoảng”, “Tạo biến thể”, “Gửi duyệt” có lý do disabled cụ thể; lỗi backend vẫn là quyết định cuối.

### Hàng duyệt

- Mở scenario thấy kết quả CARLA nền nếu có; không tự chạy/quay video chỉ vì chuyển selection.
- Nút “Chạy mô phỏng” tiếp tục tạo lượt quay ba góc chủ động. Lúc đang chờ: “Đã ưu tiên · chờ lượt CARLA hiện tại kết thúc”, không hứa hiện ngay.
- Lượt kiểm chứng nền và lượt quay hiển thị nguồn/job/map riêng. Nếu video có telemetry mới thì đó là bằng chứng của lượt quay, không gán nhầm kết quả nền của cấu hình khác lên nó.
- Giữ player, bố cục góc nhìn, tốc độ, phím tắt và fullscreen hiện có. Không thêm cột thứ tư.

### Báo cáo

Thống kê số ứng viên trước/sau V1, số concrete bị V2 từ chối, tỷ lệ đủ dữ liệu V3 và cảnh báo theo mã/actor. Tách lỗi hạ tầng và vi phạm vật lý; mẫu số là kịch bản/revision, không cộng số tick hoặc attempt thành số kịch bản. Chưa có nhãn tay thì không gọi các tỷ lệ này là precision/recall.

## 10. Lộ trình thực thi theo thứ tự

### P0 — Nghiệm thu phần đang dở trước

- Review và commit độc lập MVP `physics_result` đang ở working tree; chưa đè/rút bỏ thay đổi đang có.
- Mở CARLA thật, kiểm ba loại tình huống; xác nhận collector bắt được khởi tạo và không làm hỏng video.
- Bổ sung lý do inconclusive cụ thể; đo độ phủ, kiểm thời gian và cảm biến. Hoàn thiện checksum snapshot đầu vào, tránh reference mới ghép `.xosc` cũ.
- Đo tính tương đương dynamics giữa no-rendering/render bằng fixed timestep và cùng cấu hình. Nếu không tương đương trong dung sai, không dùng chung kết quả để dedup validation.

**Xong khi:** có ca thật với artifact và kết quả đối chiếu được, legacy vẫn xem được; không chỉ test mock/JSON.

### P1 — Chốt contract và policy

- Nhóm xác nhận định nghĩa V1/V2/V3, eligible, background map, hard rule/soft warning, submit/library policy.
- Sửa `rules.md` → `data_model.md` → `api.md` → `error_flows.md` → AGENTS, xử lý các đoạn cũ mâu thuẫn “CARLA chỉ CLI”/“chưa có biến thể”.
- Chọn MVP: một server, không preempt, mọi concrete Run thật đạt esmini được xét nền, CARLA warning chưa chặn duyệt. Town05 nền để đồng nhất review và so tốc độ; nếu mục tiêu cần vị trí thì chốt đường thẳng riêng và chấp nhận không tái dùng kết quả qua hai map.

**Xong khi:** contract định nghĩa rõ, không tự suy rằng “tất cả phải chạy” nghĩa “tất cả phải đạt mới được duyệt”.

### P2 — Chuẩn hóa V1/V2 dùng chung

- Tạo module validator miền và concrete, dùng schema typed và config có version; không rải ngưỡng trong React/API/worker.
- V1 gọi khi trích miền và lưu khoảng; V2 gọi sau resolve trước generate cho bản gốc, validate lại và biến thể.
- API trả lỗi cấu trúc `{code, layer, fields, values, limit, message}`; UI hiện field-level và giữ bản nháp.
- Worker dùng cùng hàm, không tin kết quả client; lưu ứng viên bị loại và ValidationResult để báo cáo.
- Test các ví dụ ngoài miền, NaN/Inf, đổi đơn vị, thiếu dữ liệu, tổ hợp phanh, profile, miền có một phần tổ hợp khả thi, ego proxy và wrong_way chưa được generator hỗ trợ.

**Xong khi:** bộ số rõ ràng bất hợp lệ bị ngăn trước simulator; scenario gốc và biến thể có cùng policy.

### P3 — Runner nền độc lập render

- Tách `execute_carla` khỏi khối camera/ffmpeg hiện tại; purpose validate chỉ telemetry/collision, không tạo video.
- Đưa cleanup, snapshot nguồn, timestep/seed, timeout và restore rendering về chung một lifecycle manager.
- Không dùng nhánh hiện tại `render_carla` vốn từ chối no-rendering cho lượt nền; không chèn một flag vào rồi quên bỏ các yêu cầu frame/video.
- Bảo toàn API/media legacy; lưu telemetry và result bền vững theo attempt. Lỗi validation không xóa media render thành công.

**Xong khi:** một ca nền có kết quả, không camera/MP4; chạy ngay ca quay sau đó được đủ ba video; settings không rò sang lượt tiếp.

### P4 — Dispatcher ưu tiên và recovery

- Thêm task/outbox/lease, unique constraints cho active request phù hợp, claim dưới transaction.
- Chuyển mọi lượt CARLA qua dispatcher; bỏ đường cũ có thể bypass lock. Giữ default worker esmini độc lập.
- Thực hiện render-first ở ranh giới job, timeout, retry có giới hạn, circuit breaker khi CARLA unavailable, fairness có thể cấu hình.
- Broker mất: outbox còn; worker chết: attempt không được gán passed; restart không làm chạy hai world owner.

**Xong khi:** test thứ tự `background50 → render100 → background51`, kể cả duplicate click, restart và broker lỗi; không chỉ xem thứ tự log thủ công.

### P5 — Trigger tự động và phiên bản kết quả

- Sau khi Run lưu đủ artifact, tạo yêu cầu nền idempotent cho eligible concrete; làm tương tự sau khi biến thể đạt esmini.
- Reconciler xử lý khoảng hở transaction; server tắt thì giữ yêu cầu chờ cùng lý do, không làm Run thất bại.
- Render thực hiện có đủ bằng chứng và fingerprint phù hợp có thể đáp ứng pending validate cùng revision; không nhập nhằng hai attempt hoặc hai map.
- Sửa tham số, đổi nguồn, validator hoặc controller: supersede yêu cầu cũ theo quy tắc; giữ lịch sử và không dùng kết quả cũ để nói bản mới đạt.

**Xong khi:** nạp lại/poll/retry không tạo trùng lượt ngoài ý muốn; số eligible và terminal đối chiếu được.

### P6 — UI, báo cáo và nghiệm thu tải

- Thêm trạng thái hậu kiểm Run và evidence ba lớp; kết nối lỗi V1/V2 với form; có filter mã lỗi và lớp.
- Kiểm 1440/1024/390 px, light/dark, keyboard, role, dữ liệu cũ. Không thêm nút khó hiểu chỉ để lấp chỗ.
- Chạy workload 100 concrete đủ điều kiện và xen lượt xem ở ca 50; ghi wait time, execution time, resource usage và tỷ lệ inconclusive/error.
- Đo lại latency có/không render để quyết định quota/retry và có cần server thứ hai. Chưa đo thì không đặt SLA giả.

**Xong khi:** thao tác ưu tiên được chứng minh, báo cáo đếm đúng, ngưỡng/cấu hình có provenance; rủi ro còn lại được ghi rõ.

## 11. Bản đồ file cần sửa khi thực thi

| Nhóm | File/khu vực |
|---|---|
| Contract | `docs/rules.md`, `docs/data_model.md`, `docs/api.md`, `docs/error_flows.md`, `AGENTS.md` |
| V1/V2 | `pipeline_core/logical.py`, `parameters.py`, `variants.py`; thêm validator/schema dùng chung |
| Gốc và biến thể | `pipeline.py`, `pipeline_core/generate.py`, `main.py`, `worker.py` |
| Runner | `pipeline_core/carla_review.py`, `review_physics.py`, `review_simulations.py`; tách execute/capture |
| Bền vững/điều phối | `models.py`, `db.py`, module scheduler/outbox/lease mới, `docker-compose.yml` |
| UI | `page.tsx`, `WorkspaceScreens.tsx`, `ReviewSimulator.tsx`; component validation dùng chung, style theo DESIGN |
| Kiểm chứng | test unit V1/V2, API quyền/migration/legacy, scheduler integration, runner lifecycle, live CARLA |

Không đưa tính năng ScenarioMiner vào `src/`. Không chạy script thử nghiệm vật lý trên endpoint đang do scheduler sở hữu.

## 12. Bộ tình huống nghiệm thu bắt buộc

1. 100 scene có 0/nhiều event: số job nền khớp eligible concrete, không ép bằng số scene.
2. Concrete ngoài miền hoặc tổ hợp phanh 40 m/s² bị chặn theo policy trước khi gọi simulator; dữ liệu quan sát gốc không đổi.
3. Một scenario lỗi không làm mất kết quả các scenario khác; ứng viên bị lọc còn lý do truy vết.
4. Nền 50 đang chạy, request render100 đến: không chạy đồng thời, không mất task51; video đủ đầu/cuối ba góc.
5. Double click và hai người cùng xem: chỉ một active render đúng revision; video cũ không reset timeline khi polling.
6. Worker chết/lease hết hạn/script cũ còn chạy: không có hai chủ sở hữu endpoint; recovery không publish artifact dở thành succeeded.
7. Tắt CARLA/Redis rồi bật lại: Run vẫn giữ kết quả cơ bản, hậu kiểm tự phục hồi có giới hạn và không bùng retry.
8. Render sau no-rendering và chiều ngược lại: không rò camera, callback, actor, setting; physics không bị thay bằng trạng thái video.
9. Đổi revision/map/controller: không reuse nhầm kết quả; đổi ngưỡng nếu đủ telemetry thì re-score được mà không mô phỏng lại.
10. Va chạm/ego proxy/thiếu actor/thiếu mốc thời gian được phân loại đúng; không coi error hoặc inconclusive là đạt vật lý.
11. Engineer/reviewer dùng được viewer; chỉ reviewer quyết định; dữ liệu cũ nullable vẫn hiển thị được.
12. Báo cáo đếm scenario revision duy nhất và chỉ rõ mẫu số; không cộng retry, tick hay số camera thành số ca.

## 13. Đánh giá cuối cùng để nhóm chốt

Nên triển khai theo hướng đề xuất, với bốn lựa chọn MVP: **đếm theo concrete scenario; một chủ sở hữu CARLA; ưu tiên ở ranh giới job; tách kết quả kiểm chứng khỏi quyết định duyệt**.

“Tất cả ca đủ điều kiện được đưa qua CARLA” là mục tiêu độ phủ hậu kiểm. Nó không tự đồng nghĩa mọi ca phải đạt vật lý hoặc phải có video trước khi reviewer làm việc. Hai chính sách đó cần nhóm quyết định riêng, dựa trên dữ liệu và chi phí thực tế.

## 14. Bổ sung: esmini theo Run trước, CARLA tự kiểm và quay video từng ca

Ngày bổ sung: 2026-11-30. Mục này đánh giá đề xuất mới của nhóm và cập nhật phương án thực thi, giữ nguyên các nội dung đã có.

### 14.1. Đối chiếu: ý nào đã có, ý nào mới?

| Ý kiến mới | Plan trước đã có chưa? | Đánh giá và xử lý |
|---|---|---|
| Kịch bản qua esmini trước CARLA | Có, mục 2 và 6 | Giữ. Đơn vị chạy là concrete scenario sinh từ event, không phải mỗi file log một lượt. |
| Hoàn tất toàn bộ giai đoạn esmini của Run rồi mới xử lý CARLA theo lô | Có định hướng MVP ở mục 6/P5, nhưng chưa nêu rào chắn thực thi đủ rõ | Bổ sung batch barrier theo Run và snapshot danh sách eligible. |
| CARLA nền tự render để người dùng mở ra có video | Chưa; mục 1/3/P3 trước đề xuất không render và quay theo yêu cầu | Hợp lý về trải nghiệm, khả thi với đường capture hiện có; chọn làm phương án mới, đổi lại tăng chi phí graphics, encode và lưu trữ. |
| Người dùng xem ca chưa tới lượt thì ưu tiên ca đó | Có, mục 4 và 7 | Giữ cơ chế không cắt ngang; đổi từ tạo thêm render job sang nâng ưu tiên job tự động đang chờ khi trùng revision/cấu hình. |
| Qua CARLA kiểm từng ca và render ca đó | Có thứ tự từng ca, chưa có tự render mọi ca | Chấp nhận nếu hiểu **một lượt thực thi thu cả telemetry và hình**. Không mặc định chạy hai lượt cho cùng ca. |

**Kết luận:** bổ sung phương án này vào plan. Không có lý do để bác bỏ toàn bộ đề xuất; cần sửa cách diễn đạt “check rồi render” và làm rõ điều kiện ưu tiên, batch, dữ liệu và chi phí.

### 14.2. Luồng mới được đề xuất

```text
Giai đoạn A — xử lý cơ bản của một Run
  đọc log → detect → V1 → resolve concrete → V2
  → sinh từng kịch bản → thử esmini → V3-esmini
  → lưu kết quả/artifact của mọi ca, ghi rõ ca lỗi/bỏ qua
  → đóng batch esmini của Run

Giai đoạn B — hậu kiểm và chuẩn bị video, bất đồng bộ
  lấy snapshot M kịch bản đủ điều kiện từ batch đã đóng
  → CARLA ca 1: chạy + thu telemetry + ghi hình ba góc
               → chấm V3-CARLA + mã hóa MP4 + lưu kết quả
  → CARLA ca 2: tương tự
  → …

Người dùng chọn xem:
  video đúng phiên bản đã sẵn sàng → phát artifact
  ca đang chờ CARLA               → nâng ưu tiên cùng job
  ca đang chạy/đang mã hóa         → theo dõi cùng job, không tạo trùng
  esmini của Run chưa xong         → báo chờ giai đoạn A, ghi nhận nhu cầu xem
```

“Chạy nền” trong phương án mới nghĩa là backend tự làm bất đồng bộ, **không còn đồng nghĩa no-rendering**. Có thể render off-screen phía server và ghi video cho trình duyệt mà không cần mở cửa sổ simulator trên máy reviewer. Không khởi chạy server dùng chung với cấu hình tắt graphics không hỗ trợ quay camera.

V1/V2, kiểm chứng esmini, quyền truy cập, checksum/version, outbox, lease và cơ chế recovery trong phần trước vẫn cần thiết.

### 14.3. Không chạy hai lần chỉ để kiểm rồi quay

Trình tự kỹ thuật nên là:

1. Claim endpoint, nạp đúng map, gắn camera và bộ thu dữ liệu ngay từ đầu theo mốc khởi tạo được kiểm chứng.
2. Thực thi kịch bản một lần; đồng thời lấy frame và telemetry.
3. Kết thúc và dọn actor/callback/sensor. Chấm dữ liệu vật lý và mã hóa video từ dữ liệu đã ghi.
4. Công bố artifact đúng phiên bản, với trạng thái kiểm chứng và trạng thái video riêng.

Không cần đợi kết luận vật lý mới bắt đầu thu hình: khi đó diễn biến đã chạy qua, muốn quay đủ đầu/cuối lại phải chạy lại. Nếu nhóm muốn chỉ mã hóa/giữ video cho một số loại kết quả thì có thể xử lý sau khi đã thu frame; đó là chính sách lưu trữ khác, không phải lý do tạo thêm lượt simulator mặc định.

Giữ video của ca có cảnh báo, kể cả va chạm, để reviewer xem bằng chứng. Validator lỗi hoặc inconclusive không tự hủy video đã ghi thành công. Ngược lại, encode lỗi không xóa telemetry và kết luận kiểm chứng hợp lệ. Mỗi nhánh có lý do lỗi/retry riêng; nếu chưa lưu đủ frame thì phải quay lại, không giả định encode retry luôn có dữ liệu.

MVP có thể xử lý capture → chấm → encode → lưu xong từng job rồi mới nhận job tiếp để đơn giản. Bước sau có thể tách encode sang CPU worker để nhả CARLA sớm, nhưng phải có frame staging bền vững, giới hạn dung lượng và quản lý vòng đời rõ ràng. Chưa hứa latency thấp bằng việc chỉ đổi priority.

### 14.4. Batch barrier: “esmini xong hết” được hiểu thế nào?

- Rào chắn áp dụng **theo một Run**, không phải đợi mọi Run trên toàn hệ thống. Run mới không ngăn CARLA xử lý batch của Run cũ đã sẵn sàng.
- Mọi ứng viên của batch phải được phân loại: thử xong, không sinh được, thiếu dữ liệu hoặc bị bỏ qua có lý do. “Xong hết” không có nghĩa tất cả phải passed.
- Mỗi concrete chỉ vào CARLA khi đáp ứng eligibility đã chốt: Run thật, source/artifact đã commit, phiên bản nguồn xác định, XML/esmini đạt và đủ dữ liệu tham chiếu. Cảnh báo vật lý esmini vẫn tuân policy hiện có; chưa tự thêm điều kiện phải `physics_status=passed`.
- Nếu một ca esmini lỗi thì ghi lý do và tiếp tục các ca còn lại; không chờ vô hạn và không tự đưa ca lỗi đó qua CARLA.
- Run bị crash/failed giữa chừng không tự được coi là đã đóng batch bình thường. Recovery phải quyết định retry/đóng batch một phần có ghi nhận, rồi mới tạo snapshot eligible tương ứng; không âm thầm hậu kiểm từ dữ liệu commit dở.
- Chốt batch và ghi outbox bằng thao tác bền vững/idempotent. Reconciler khôi phục enqueue nếu chết sau commit, không cần trình duyệt mở để tiến trình tiếp tục.
- Biến thể tạo sau này là yêu cầu hậu kiểm bổ sung sau esmini của chính biến thể, không mở lại batch Run cũ hoặc thay đổi mẫu số lịch sử của nó. UI có thể hiển thị riêng ca gốc và biến thể.

Trong MVP theo đề xuất này, nếu người dùng muốn xem ca đã qua esmini nhưng Run còn đang xử lý các ca khác, hệ thống ghi nhận nhu cầu ưu tiên và chờ batch barrier. Không tự bypass rào chắn rồi vẫn mô tả là “esmini xong hết trước”. Nếu nhóm muốn cho xem sớm thì đó là ngoại lệ cần chốt riêng.

### 14.5. Ưu tiên: nâng job chờ thay vì tạo lượt render trùng

Giả sử batch đã đóng và có 100 kịch bản đủ điều kiện:

```text
CARLA đang chạy ca 50, tự động có quay video.
Người dùng yêu cầu xem ca 100, job 100 đang queued.

→ nâng job 100 lên lớp tương tác trong transaction
→ hoàn tất job 50 và trả endpoint về trạng thái an toàn
→ chạy job 100: cùng lượt có telemetry + ba video
→ trở lại ca 51, 52, …, 99
→ không chạy lại job 100 ở cuối danh sách
```

Khác quan trọng so với mục 7: **mọi job tự động giờ đều render**, nên điều kiện “render-first” không còn đủ. Scheduler chọn theo **interactive/user-requested trước automatic**, kết hợp FIFO/aging/fairness; `purpose=render` chỉ mô tả loại công việc, không đại diện độ ưu tiên nữa.

| Trạng thái ca được chọn | Hành vi |
|---|---|
| Có ba video hợp lệ, đúng revision/cấu hình | Phát ngay; không tạo simulation job mới. |
| Job tự động còn queued | Gắn người yêu cầu vào cùng job, nâng ưu tiên; giữ fingerprint và attempt history. |
| Đang chạy có camera từ đầu | Theo dõi cùng job tới khi video sẵn sàng; không cắt và chạy lại. |
| Đang encode | Chờ encode; không enqueue CARLA lại chỉ vì MP4 chưa xong. |
| Chưa qua batch barrier/eligibility | Ghi nhận nhu cầu, hiện đúng bước đang chờ; chưa cấp endpoint. |
| Job lỗi hoặc video thiếu/hỏng | Retry rõ ràng theo nguyên nhân; không lặng lẽ tạo vô hạn lượt mới khi GET/poll. |
| Video của revision cũ | Có thể xem như lịch sử có nhãn; không dùng để nói revision mới đã được xem/kiểm chứng. |

Double click và nhiều reviewer cùng chọn một ca phải gom vào một active job phù hợp. Không giảm priority chỉ vì một người đóng panel trong khi người khác đang chờ. Nếu chỉ một server, yêu cầu xem vẫn có thể phải chờ job hiện tại và encode; UI không hứa phát ngay khi chưa có artifact.

### 14.6. Cập nhật mô hình task và trạng thái

Giữ các đối tượng trong mục 8, bổ sung/tinh chỉnh:

- Job tự động mặc định dùng purpose như `validate_and_render`; thêm `origin=automatic|user` hoặc trường tương đương và dấu yêu cầu tương tác. Quyền nâng priority do backend quyết định.
- Unique/dedup key dựa trên scenario revision và execution fingerprint cùng yêu cầu media, không dựa vào origin. Hai người yêu cầu xem không tạo hai lượt cùng nội dung.
- Lưu riêng `execution_status`, `validation_status`, `media_status` (ví dụ pending/capturing/encoding/ready/error), để “đã kiểm” không bị hiểu là “đã có video”. Có thể map về status cũ cho client legacy, nhưng không mất chi tiết mới.
- Theo dõi association của job với batch và người yêu cầu; nâng priority không được làm lệch bộ đếm completion của batch.
- Lưu media và telemetry cùng source/attempt provenance. Lượt quay lại tạo attempt mới; không thay âm thầm kết quả cũ mà reviewer đang xem.
- Chế độ validate không render ở plan cũ có thể giữ cho CLI hoặc mở rộng sau; **không bắt buộc triển khai thành hai đường mặc định trong MVP mới**.

Việc bắt buộc reviewer đã xem video trước approve/reject là một policy khác. Đề xuất mới đảm bảo sản xuất video tự động, chưa đủ định nghĩa thế nào là “đã xem”. Không tự thêm watch-time gate hoặc chặn quyết định khi nhóm chưa chốt contract. Hiển thị lỗi/chưa có video rõ ràng để reviewer biết thiếu bằng chứng.

### 14.7. UI và theo dõi tiến độ cho phương án mới

**Nạp log:** vẫn tách hai giai đoạn, không thay đổi ngữ nghĩa `Run.succeeded` cũ mà thiếu migration:

```text
Xử lý và thử esmini: hoàn tất
CARLA: 48/120 ca đã thực thi
Video: 45/120 ca sẵn sàng · 2 đang mã hóa · 1 ghi/encode lỗi
```

Ví dụ trên chỉ minh họa cách phân biệt bộ đếm; số thực lấy từ backend. V3 có passed/warning/inconclusive/error riêng, không cộng chúng thành “đạt” hoặc đếm số camera như số kịch bản. Toàn bộ workflow chỉ được gọi hoàn tất hậu kiểm/video theo tiêu chí đã công bố; Run cơ bản có thể xong trước.

**Hàng duyệt/Sự kiện:**

- Có artifact: “Xem mô phỏng” phát ngay video của job đó. Khác với việc chạy lại simulator mỗi lần người dùng bấm xem.
- Job chưa tới lượt: thao tác xem gửi yêu cầu ưu tiên. Hiện “Đã ưu tiên, chờ lượt hiện tại kết thúc”; nếu batch esmini chưa đóng thì ghi đúng lý do đó.
- Đang capture/encode: hiện đúng bước; không hiện spinner “đang chạy CARLA” khi simulator đã xong và chỉ còn ffmpeg.
- Giữ nút “Chạy lại” riêng, có xác nhận hành vi qua nhãn rõ ràng và quyền hiện có, không trộn với nút phát video đã lưu.
- Giữ ba góc một timeline, tốc độ phát, fullscreen/phím tắt và panel bằng chứng theo job. Không tự enqueue lượt mới do polling hay đổi layout.

### 14.8. Đánh giá chi phí và giới hạn

Phương án mới phù hợp khi nhóm muốn video có sẵn cho mọi ca hậu kiểm và reviewer ít phải chờ khi mở. Nó tận dụng một lượt CARLA cho cả video lẫn telemetry, tránh phải chạy lại ca đã kiểm chỉ để có hình.

Đánh đổi là render, encode và lưu ba video cho cả những ca có thể không ai xem. Cần giới hạn số frame/độ phân giải/thời lượng, dung lượng staging và retention có thông báo trạng thái media hết hạn. Không xóa source/validation chỉ vì dọn video; artifact đang có reviewer sử dụng phải có quy tắc giữ phù hợp.

Batch barrier làm video đầu tiên của Run đến muộn hơn phương án enqueue dần sau từng ca esmini. Đây là lựa chọn đơn giản, dễ đối chiếu và phù hợp yêu cầu mới; không nên hứa nó nhanh nhất. Benchmark trên phần cứng nhóm trước khi chốt quy mô hoặc SLA.

Không chấp nhận các cách hiểu sau:

- Phải chờ **tất cả ca đều đạt esmini** mới xử lý phần đạt: một ca lỗi sẽ chặn vô ích cả batch. Cần tất cả có kết quả phân loại, không phải đều passed.
- Một ca CARLA bắt buộc chạy kiểm xong rồi mô phỏng lại để quay: tốn thêm lượt và video có thể không phản ánh lượt đã chấm. Thu hai loại dữ liệu trong cùng lượt.
- Cắt ca 50 giữa chừng rồi tiếp tục tại tick cũ: vẫn ngoài MVP, không có cơ chế checkpoint đầy đủ.
- Tăng concurrency trên cùng endpoint để vừa nền vừa xem: có thể đụng world; tiếp tục dùng một chủ sở hữu hoặc endpoint riêng.
- Tự đổi warning thành reject, hoặc coi có video là passed vật lý: vẫn phải tách các trạng thái.

### 14.9. Phần nào của lộ trình cũ được giữ, phần nào cần áp dụng bổ sung?

| Pha cũ | Áp dụng theo phương án mới |
|---|---|
| P0 | Giữ nghiệm thu telemetry/video trên CARLA thật. So sánh no-rendering/render chỉ còn cần nếu vẫn muốn hỗ trợ/reuse kết quả giữa hai chế độ; chưa phải điều kiện để xây đường tự quay duy nhất. |
| P1 | Bổ sung policy batch theo Run, automatic render, interactive promotion, media completion và retention. Vẫn sửa contract trước code. |
| P2 | Giữ nguyên V1/V2, cùng các ví dụ/test đã nêu. |
| P3 | Tách lifecycle execute/telemetry/capture/encode để dùng một lượt `validate_and_render`; không bắt buộc xây runner nền không camera trước. |
| P4 | Giữ lease/recovery/dedup; thay render-first bằng interactive-first, nâng cùng job queued. |
| P5 | Đóng batch sau esmini, ghi outbox cho mọi eligible concrete và tự quay từng ca; biến thể là batch bổ sung riêng. |
| P6 | UI tách execution/validation/media; đo workload tự quay 100 ca và ưu tiên xem ca chưa tới lượt, cùng chi phí lưu video. |

Các tiêu chí nghiệm thu mục 12 vẫn giữ phần không xung đột. Test chuyển no-rendering/render áp dụng khi tính năng đó thực sự được bật; không buộc thêm đường chạy không render vào MVP chỉ để đáp ứng một test của phương án cũ.

### 14.10. Tiêu chí nghiệm thu bổ sung

1. Trước khi batch esmini đóng, chưa có ca của batch đó được cấp CARLA; sau khi đóng, chỉ eligible concrete được enqueue tự động, có snapshot/outbox bền vững.
2. Một ca esmini lỗi không làm các ca đạt bị kẹt mãi; lý do skip và trạng thái batch phục hồi được sau restart.
3. Một lượt CARLA tự động tạo telemetry cùng ba video đúng cùng attempt; kiểm chứng warning vẫn có thể có media ready.
4. Đang ca 50, bấm xem ca 100: job 100 được nâng ưu tiên và chạy sau ca đang chiếm endpoint; không tạo bản sao và không chạy ca 100 lần nữa khi tới cuối lô.
5. Bấm xem ca 50 đang chạy không làm restart hoặc cắt video; bấm xem khi ca đó encode không tạo lượt CARLA mới.
6. Video đúng revision đã ready thì xem không enqueue simulation; media thiếu/hỏng trả lý do và đường retry rõ ràng.
7. Encode lỗi nhưng physics đã xong: giữ kết quả, trạng thái media lỗi; thiếu telemetry nhưng có video: giữ media, validation inconclusive/error; không gộp thành một dấu đạt.
8. Backend tắt/khởi động lại, người dùng đóng web hoặc Redis lỗi: các yêu cầu tự quay không mất, không phát sinh hai chủ sở hữu world.
9. Bộ đếm eligible/executed/validation/media-ready đối chiếu được theo revision, không bị nâng priority, retry hoặc ba camera làm tăng sai.
10. Kiểm artifact cũ, role, một góc lớn/ba góc, fullscreen, phím tắt và timeline giữ tương thích. Chỉ thêm tính năng tự động mới sau khi contract được cập nhật.

Đây là bổ sung hợp lý vào kế hoạch, không phải xác nhận code hiện đã có auto render theo lô hoặc scheduler ưu tiên. Lượt chỉnh tài liệu này không đổi pipeline, API, schema hay UI.

## 15. Khi nào cần báo “CARLA tái hiện lệch so với esmini”?

Ví dụ một ca phanh gấp có video đầy đủ. Tại cùng mốc sau khi bắt đầu phanh, esmini cho tốc độ 4 m/s còn CARLA đo được 6 m/s. Reviewer cần biết **xe nào lệch, lệch bao nhiêu, trong bao lâu** để đối chiếu với cảnh phanh. Hai tốc độ riêng lẻ đều có thể hợp lý về vật lý. Chỉ riêng độ lệch 2 m/s chưa xác định được nguyên nhân là giới hạn của xe, bộ điều khiển, chuyển đổi kịch bản hay căn thời gian.

### Điểm xuất phát trong code

- [physics_limits.json](../apps/api/scenariominer/pipeline_core/physics_limits.json) phiên bản 1.0.0 đã có `carla_tracking_speed_error = 1.5` m/s (5,4 km/h). [tracking_errors](../apps/api/scenariominer/pipeline_core/physics_check.py) nội suy tốc độ esmini theo thời gian CARLA và sinh `TRACKING_ERROR` cho từng vai khi có mẫu có sai số tuyệt đối **lớn hơn** ngưỡng. Bằng ngưỡng chưa kích hoạt. Một mẫu vượt ngưỡng đã đủ kích hoạt luật hiện tại.
- [review_physics.py](../apps/api/scenariominer/pipeline_core/review_physics.py) trong nhánh làm việc đã tính RMS và sai số tốc độ tuyệt đối lớn nhất cho Ego và Actor. Đề xuất tận dụng cùng telemetry của job quay ở mục 14. Khi triển khai, cập nhật mô tả “chỉ dùng ở CLI CARLA” trong JSON cho đúng với nơi dùng.

### Quy tắc đề xuất cho V3

1. **So đúng đối tượng và thời gian.** Ghép Ego với Ego, Actor với Actor, cùng revision và reference của kịch bản. Dùng giây mô phỏng tính từ mốc khởi tạo đã xác minh, nội suy trong đoạn có dữ liệu của cả hai. Thiếu vai, thiếu đoạn phanh, mất mốc đầu hoặc có khoảng trống quá lớn thì báo **Chưa đủ dữ liệu đối chiếu**. Với Town05 và đường thẳng esmini, chỉ kết luận về độ bám tốc độ. Ngay cả khi tốc độ khớp, xe cut-in vẫn có thể đổi làn sai lúc.
2. **Đo cả biên độ lẫn thời lượng.** Với từng vai, lấy trị tuyệt đối của chênh lệch tốc độ ở mỗi mẫu. Đề xuất giữ 1,5 m/s làm mốc thử ban đầu và thêm thời gian vượt liên tục vào cùng file JSON, ví dụ **0,5 s để thử nghiệm**. Tính thời lượng từ timestamp mẫu đầu đến mẫu cuối liên tiếp vượt ngưỡng. Mẫu về bằng hoặc dưới ngưỡng kết thúc đoạn. Hai đoạn ngắn rời nhau không cộng dồn. Một đỉnh ngắn vẫn xuất hiện trong số liệu cực đại để reviewer tra lại. Luật kiểm bước nhảy tốc độ vật lý vẫn được chấm độc lập.
3. **Báo ngay tại ca cần xem.** Nếu bất kỳ vai nào vượt liên tục đủ thời lượng, hiển thị **Lệch tốc độ so với esmini** ngay cả khi video đã sẵn sàng. Ví dụ bằng chứng minh họa: “Ego lệch liên tục từ 2,0 đến 2,7 s. Lệch lớn nhất 2,0 m/s, ngưỡng 1,5 m/s.” Lưu vai, đoạn thời gian, cặp tốc độ tại đỉnh và phiên bản policy. Hiển thị riêng kết quả kiểm vật lý, giữ video cho reviewer quyết định. Chỉ bật tua tới mốc khi đã xác minh đồng hồ video khớp telemetry.
4. **Chốt ngưỡng bằng dữ liệu.** Chạy thử trên cut-in, phanh gấp và người đi bộ, có cả ca nhóm xác nhận bám tốt lẫn ca lệch rõ. Đối chiếu cảnh báo với nhận xét reviewer theo từng vai, đặc biệt ở tốc độ đi bộ vì cùng sai số 1,5 m/s có ý nghĩa rất khác với ô tô. Thử các cặp biên độ/thời lượng, ghi số ca báo nhầm và bỏ sót trên tập đối chiếu riêng trước khi chốt. Nếu cần ngưỡng riêng cho người đi bộ, chọn theo loại tác nhân. Ghi đơn vị, tập hiệu chỉnh và phiên bản policy trong JSON. Đổi policy thì chấm lại từ telemetry đầy đủ và reference đã lưu, giữ kết quả cũ để truy vết.

**Nghiệm thu.** Với cấu hình thử trên, sai số đúng 1,5 m/s không báo. Sai số 2 m/s trong một tick chỉ ghi nhận đỉnh. Sai số 2 m/s kéo dài đúng 0,5 s phải báo đúng vai và đoạn. Hai đoạn 0,3 s bị ngắt bởi mẫu khớp không kích hoạt cảnh báo kéo dài. Thiếu telemetry trong pha cần kiểm phải hiện “Chưa đủ dữ liệu” dù video vẫn phát. Khi chỉ sai lệch tốc độ tham chiếu, giao diện phải thể hiện rõ phép so sánh đã vượt ngưỡng, tránh gắn nhãn chung “vi phạm vật lý”.
