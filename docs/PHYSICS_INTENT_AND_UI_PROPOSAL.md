# Hiểu ý tưởng kiểm chứng vật lý và đề xuất tích hợp UI

Ngày: 2026-11-29. Đây là tài liệu phân tích và đề xuất, **không phải hành vi đã triển khai hoặc quyết định đã chốt của nhóm**.

Phạm vi đọc: commit `50dd918` của Vietzanh, `physics_validation.md`, validator, controller CARLA, bộ script kiểm chứng, đường gọi pipeline/API/model và UI hiện tại. Không chạy lại mô phỏng hay xác nhận độc lập các số đo thực nghiệm được nêu trong tài liệu của tác giả.

## 1. Diễn đạt lại ý kiến cho dễ hiểu

> Từ cùng một kịch bản đã sinh, chạy esmini để lấy chuyển động mà kịch bản yêu cầu. Kiểm tra chuyển động đó có bất hợp lý không, chẳng hạn vận tốc hoặc vị trí nhảy đột ngột. Sau đó chuyển kịch bản sang CARLA, cho xe chạy bằng controller và mô hình động lực học, ghi lại chuyển động thực hiện được. So kết quả CARLA với mốc esmini để xem xe mô phỏng có làm được điều kịch bản yêu cầu hay không, và sai lệch bao nhiêu.

Nói theo hai câu hỏi:

1. **Kịch bản đang yêu cầu điều gì, có dấu hiệu vô lý không?** Dùng quỹ đạo esmini và bộ luật kiểm tra.
2. **Xe trong cấu hình CARLA này có thực hiện được yêu cầu đó không?** Dùng chuyển động đo được từ CARLA và so với mốc tham chiếu.

Đây là cách hiểu phù hợp nhất với code đã đọc. Ý định cá nhân của tác giả ngoài phần thể hiện trong code/tài liệu vẫn cần nhóm xác nhận.

## 2. Ba từ dễ gây hiểu nhầm

### 2.1. “Lấy esmini làm ground truth”

Nên gọi là **quỹ đạo tham chiếu của kịch bản** thay vì ground truth vật lý.

Trong thiết kế hiện tại, esmini cho biết `.xosc` được thực thi thành chuyển động như thế nào. Nếu generator viết lệnh tốc độ bất hợp lý, quỹ đạo tham chiếu cũng có thể bất hợp lý. Vì vậy phải kiểm tra chính quỹ đạo tham chiếu trước khi dùng nó để chấm CARLA.

Phân biệt ba nguồn:

| Nguồn | Ý nghĩa | Không nên suy ra |
|---|---|---|
| Log AV2 | Quan sát đầu vào để phát hiện và trích tham số | Mọi mẫu đều sạch, không nhiễu hoặc không sai |
| Quỹ đạo esmini | Chuyển động tham chiếu từ kịch bản đã sinh | Chuyển động đó chắc chắn khả thi ngoài đời |
| Quỹ đạo CARLA | Kết quả thực hiện với xe, controller, bản đồ và cấu hình cụ thể | Bằng chứng tuyệt đối cho mọi xe và điều kiện thực |

Có hai phép so khác nhau: **log → kịch bản có giữ được tình huống không** và **kịch bản → xe CARLA có bám được không**. Không gộp RMSE của hai phép so thành một chỉ số chung.

### 2.2. “Lấy log test trong Unreal Engine”

Theo code, không phải nhét trực tiếp file AV2 vào Unreal. Luồng thử nghiệm đang là:

```text
Log AV2 → phát hiện sự kiện → trích tham số → sinh bản esmini .xosc + .xodr
                                              │
                     ┌────────────────────────┴──────────────────────────┐
                     ▼                                                   ▼
                 chạy esmini                               compile_carla_xosc
                     │                                                   │
              reference.json                             carla.xosc + controller
                     │                                                   │
              check_trajectory                            ScenarioRunner → CARLA
                     │                                                   │
              cảnh báo tham chiếu                               control_log.csv
                     └────────────────────────┬──────────────────────────┘
                                              ▼
                                   check_carla + compare_case
```

`control_log.csv` là **log mới đo từ mô phỏng CARLA**, khác với log AV2 ban đầu. Nhóm thao tác qua CARLA Python API và ScenarioRunner, không viết bài kiểm tra trực tiếp trong Unreal Editor.

### 2.3. “CARLA có vật lý sẵn nên chạy được là đạt”

“Chạy được” có thể chỉ là tiến trình kết thúc hoặc đã có video. Xe vẫn có thể phanh không đủ, bám sai tốc độ, đứng yên, spawn sai hoặc va chạm.

Ngược lại, sai lệch CARLA cũng có thể do controller, mẫu xe, hộp số, ánh xạ bản đồ hoặc cách đồng bộ thời gian, chưa đủ kết luận log gốc vô lý. Chính code của Vietzanh đã sửa controller và hệ truyền động để xử lý một số nguyên nhân này.

Ví dụ “0 lên 10 km/s”: 10 km/s = 10.000 m/s, là trường hợp cực đoan. Nếu ý là 0 lên **10 km/h** thì phải biết khoảng thời gian: tăng trong 0,05 giây tương đương khoảng 55,6 m/s²; tăng trong 5 giây chỉ khoảng 0,56 m/s². Validator phải xét `Δv/Δt`, không chỉ hai con số vận tốc. Vận tốc khởi tạo lúc spawn cũng phải tách khỏi bước nhảy giữa kịch bản.

## 3. Code đang làm gì và cho thấy tác giả muốn gì?

### 3.1. Phần đã vào hệ thống

| Code | Hành vi đã có |
|---|---|
| [`generate.py`](../apps/api/scenariominer/pipeline_core/generate.py), `simulate_file` | Sau khi có quỹ đạo esmini, gọi `check_trajectory`; kết quả đi cùng `SimulationOutcome.physics`. |
| [`physics_check.py`](../apps/api/scenariominer/pipeline_core/physics_check.py), `check_trajectory` | Kiểm tốc độ/vị trí nhảy, gia tốc, giảm tốc, jerk, vòng tròn ma sát, giới hạn người đi bộ và chồng hộp bao. |
| [`physics_limits.json`](../apps/api/scenariominer/pipeline_core/physics_limits.json) | Bộ ngưỡng có phiên bản; đây là giả định kiểm tra, không phải định luật hoặc chuẩn chứng nhận chung. |
| [`main.py`](../apps/api/scenariominer/main.py), [`worker.py`](../apps/api/scenariominer/worker.py), [`models.py`](../apps/api/scenariominer/models.py) | Scenario lưu và trả `physics_status`, `physics_checks`; các đường chạy liên quan cập nhật kết quả. |
| [`WorkspaceScreens.tsx`](../apps/web/app/WorkspaceScreens.tsx), `PhysicsPanel` | Hiện cảnh báo esmini trong Sự kiện/Hàng duyệt; hiện tại `unknown` hoặc mock thì panel không hiện. |

Kết quả hiện có là `passed`, `warning`, `unknown`. Cảnh báo vật lý **không tự đổi `sim_status`, không tự chặn gửi duyệt**.

Một số chi tiết quan trọng của validator:

- Bước nhảy tốc độ/vị trí xét trên dữ liệu thô; gia tốc và jerk suy từ vị trí đã làm mượt Savitzky–Golay, để giảm cảnh báo do nhiễu.
- Các ngưỡng hiện tại gồm tăng tốc 5 m/s², giảm tốc 8 m/s², jerk 20 m/s³, hệ số ma sát 0,8 và bước nhảy tốc độ tương đương gia tốc trên 15 m/s².
- Kết quả mỗi mã/actor chủ yếu giữ mẫu vi phạm nặng nhất (`t`, `value`, `limit`) và tổng số mẫu `count`. **Chưa có đầy đủ các khoảng thời gian vi phạm** để tô toàn bộ vùng trên timeline.
- Nhãn “passed” chỉ có nghĩa không phát hiện vi phạm theo các kiểm tra áp dụng và dữ liệu đã xử lý; khi tích hợp cần bổ sung kiểm tra đủ dữ liệu, tránh hiểu thiếu mẫu là đạt.

### 3.2. Phần CARLA vẫn là bộ thử nghiệm riêng

| File/hàm | Vai trò |
|---|---|
| [`prepare_case.py`](../scripts/carla_physics/prepare_case.py) | Chạy bản esmini `.xosc` để lấy `reference.json`; chuyển thành `carla.xosc`, chép controller, kiểm XSD. Hỗ trợ đường thẳng và `--town05`. |
| [`run_case.sh`](../scripts/carla_physics/run_case.sh) | Chạy ScenarioRunner và logger; mặc định thử không kết xuất để giảm chi phí render. |
| [`control_logger.py`](../scripts/carla_physics/control_logger.py) | Ghi frame/thời gian, vị trí, vận tốc, ga/phanh/lái/số, lệnh walker và cảm biến va chạm. Logger không tự tick world. |
| `carla_csv_to_trajectory` trong `physics_check.py` | Chuyển CSV thành dạng quỹ đạo chung; xử lý các tick đặt vận tốc khởi tạo và chuẩn hóa mốc thời gian. |
| `check_carla`, `tracking_errors` | Áp luật lên quỹ đạo CARLA, thêm va chạm cảm biến và sai lệch tốc độ so với esmini; ngưỡng tracking hiện là 1,5 m/s. |
| [`compare_case.py`](../scripts/carla_physics/compare_case.py) | Tính RMS/max sai lệch tốc độ. Trên đường thẳng còn tính sai lệch vị trí, đường đi và quãng đường; đổi dấu trục y để đối chiếu. |

`check_carla` dùng ngưỡng sai lệch tốc độ theo mẫu; chỉ số RMS/max bổ sung nằm ở `compare_case.py`. Không nên mô tả tất cả là đã có sẵn trong một hàm duy nhất.

### 3.3. Controller là phần rất quan trọng trong ý tưởng

[`scenariominer_vehicle_control.py`](../apps/api/scenariominer/pipeline_core/carla_assets/scenariominer_vehicle_control.py) thể hiện tác giả không chỉ muốn phát lại cho đẹp:

- Tăng giới hạn phanh từ 0,3 lên 1,0 để xe có thể thực hiện ca phanh gấp.
- Thêm `speed_profile` nội suy theo thời gian để bám chuyển tốc độ tuyến tính của kịch bản, thay vì nhận một tốc độ đích nhảy bậc.
- Dùng Audi A2 với cấu hình hệ truyền động một cấp được gán bằng `apply_physics_control`, nhằm xử lý hiện tượng giảm tốc bất thường trong thử nghiệm.

Như vậy, đối tượng kiểm chứng thực tế là **kịch bản + adapter + controller + cấu hình xe + môi trường**, không chỉ riêng dữ liệu AV2. Kết quả tốt với cấu hình này không tự chứng minh đúng với xe thực ngoài đời.

### 3.4. Chỗ chưa nối vào web

[`review_simulations.py`](../apps/api/scenariominer/review_simulations.py) gọi `render_carla`. Đường này hiện tạo ba video và manifest, chưa gọi `check_carla` hoặc lưu telemetry vật lý của job. `ReviewSimulation` chưa có trường kết quả kiểm chứng vật lý riêng.

Vì vậy, **panel vật lý đang thấy dưới video CARLA vẫn là kết quả esmini của Scenario**, không phải kết quả đo của video/job CARLA đó. Cần ghi nguồn rõ trước khi bổ sung thêm chỉ số.

### 3.5. Kết luận về ý định tác giả

Từ các đường gọi và mục 6 của [`physics_validation.md`](physics_validation.md), có thể suy luận tác giả đang hướng tới một lớp kiểm chứng gồm:

1. Phát hiện lỗi do kịch bản/generator tạo ra bằng esmini và luật động học.
2. Dùng CARLA đo khả năng thực hiện và tìm lỗi do controller/mô hình xe/chuyển đổi simulator.
3. Sau đó đưa kết quả CARLA về job Hàng duyệt để reviewer có bằng chứng khi xem video.
4. Về sau mới hiệu chỉnh ngưỡng và cân nhắc loại tự động một số lỗi nghiêm trọng.

Tài liệu hiện có một đoạn đã cũ: nói app chưa sinh biến thể, trong khi hệ thống hiện đã cho engineer tạo từng biến thể riêng. Khi triển khai tiếp phải theo contract hiện hành, không sao chép nguyên nhận định đó.

## 4. Đề xuất tích hợp trước mắt

**Ưu tiên bổ sung đo vào job CARLA hiện có, giữ cảnh báo để người duyệt quyết định.** Không tự chạy thêm CARLA cho mọi Run, không tự biến validator thành điều kiện loại.

### Bước 1 — Ghi telemetry trong cùng job video

- Thu thập snapshot/frame của Ego/Actor và lệnh điều khiển, dùng cùng đồng hồ mô phỏng với capture video; bổ sung cảm biến va chạm nếu dùng kết quả cảm biến.
- Tận dụng logic của logger, nhưng không bê nguyên process thứ hai vào web; phải quản lý callback/sensor và dọn chúng khi lỗi/hủy/kết thúc.
- Giữ quỹ đạo esmini đúng phiên bản `.xosc` dùng cho job. Nếu scenario đã thay đổi thì không lấy reference cũ để so.
- Không chạy song song hai runner hoặc tự load map từ một probe. Một lượt mô phỏng CARLA thu cả ba camera và dữ liệu kiểm chứng.

### Bước 2 — Tính kết quả và lưu theo job

- Lưu kết quả CARLA trên `ReviewSimulation` hoặc artifact của job, không ghi đè `Scenario.physics_status` từ esmini, `sim_status` hoặc RMSE so log.
- Ghi phiên bản validator/ngưỡng, phiên bản kịch bản hoặc checksum nguồn, simulator, map, mẫu xe/controller, thời gian kiểm tra và phạm vi dữ liệu được chấm.
- Phân biệt `not_run`, `running`, `passed`, `warning`, `error`, `inconclusive` trong thiết kế contract mới: thiếu actor, thiếu mẫu, lệch đồng hồ hoặc reference không khớp phải là chưa kết luận, không được xanh “đạt”. Đây là **đề xuất**, không phải enum hiện có.
- Giữ video xem được nếu render thành công nhưng kiểm chứng lỗi; trả riêng trạng thái media và validation. Không lấy job `succeeded` thay cho validation `passed`.
- Job cũ không có kết quả thì hiện “Job cũ chưa ghi dữ liệu kiểm chứng”, không yêu cầu chạy lại chỉ để mở video.

### Bước 3 — Chốt phạm vi Town05

MVP nên dùng **Town05 như viewer hiện tại và ưu tiên so tốc độ**. Ghi rõ chưa so vị trí cùng tọa độ; đường cong/độ dốc có thể ảnh hưởng khả năng bám, nên đây là kiểm chứng trong bối cảnh minh họa.

Muốn so vị trí/quãng đi chặt chẽ hơn thì dùng một lượt kiểm chứng riêng trên đường thẳng hoặc thiết kế phép ánh xạ hình học có kiểm chứng. Không so trực tiếp tọa độ Town05 với đường thẳng. Chưa tự thêm lượt chạy thứ hai vào mặc định vì tốn thời gian và đổi luồng đã chốt.

### Bước 4 — Đồng bộ với video trước khi cho bấm lỗi

Video có pre/post-roll và manifest ghi khoảng thời gian mô phỏng; logger hiện cũng tự đặt lại mốc 0. Phải lưu ánh xạ giữa thời gian validator và player, không dùng ngay `violation.t` làm `video.currentTime`.

Kiểm tra ánh xạ bằng một sự kiện đã biết trước (ví dụ bắt đầu phanh). Nếu không ánh xạ được chắc chắn thì vẫn hiện số liệu nhưng chưa bật “Xem tại thời điểm lỗi”.

## 5. Đề xuất UI cụ thể, giữ workspace gọn

### 5.1. Sự kiện — kiểm tra kịch bản từ esmini

Đặt ngay **dưới replay**, một disclosure mặc định thu gọn:

```text
▸ Kiểm chứng kịch bản · esmini                         2 cảnh báo
```

Khi mở: giải thích một câu “Kiểm tra chuyển động từ kịch bản, chưa phải phép đo CARLA”, rồi bảng mã lỗi/actor/thời điểm/giá trị/ngưỡng. Có link tới replay 2D khi đã có khả năng tua tương ứng.

Nếu đạt, dùng “Không phát hiện vi phạm theo bộ ngưỡng”; nếu chưa có dữ liệu thì hiện lý do thay vì bỏ hẳn panel. Biến thể xem kết quả riêng của biến thể đang chọn; giữ liên kết về scenario nguồn.

### 5.2. Hàng duyệt — hai nguồn bằng chứng tách biệt

Ngay dưới controls của video, thêm một khung thu gọn:

```text
▸ Kiểm chứng kịch bản                                 Cần xem xét
  esmini · Kiểm tra quỹ đạo tham chiếu                 2 cảnh báo
  CARLA  · Job a1b2c3d4 · Kiểm tra thực hiện            1 cảnh báo
```

Khi mở phần CARLA:

- Tóm tắt: độ phủ dữ liệu, mẫu xe, Town05, phiên bản bộ ngưỡng và số cảnh báo.
- Bảng tốc độ theo actor: RMS và độ lệch lớn nhất, đơn vị m/s; tooltip giải thích đây là sai lệch so với esmini, không phải AV2.
- Đồ thị tốc độ–thời gian: esmini nét đứt, CARLA nét liền; chọn Ego/Đối tượng, đặt cursor theo player. Đồ thị chỉ tải/mở khi người dùng cần.
- Danh sách lỗi có actor, thời điểm, mức đo và ngưỡng; bấm để tua khi đã xác minh đồng bộ.
- Với Town05, không tạo ô “RMSE vị trí = 0” hay dấu đạt giả; ghi “Chưa so vị trí: khác hệ hình học”.

Không mở thêm một cột thứ tư, không nhét cảnh báo dài vào cột Quyết định. Cột phải chỉ cần nhắc ngắn “Có cảnh báo kiểm chứng” và liên kết mở khung bằng chứng.

### 5.3. Va chạm không đồng nghĩa kịch bản hỏng

Phân biệt thông báo:

- **Chồng hình lúc khởi tạo / dịch chuyển tức thời:** dấu hiệu cần kiểm tra cách dựng hoặc thực thi.
- **Va chạm trong diễn biến:** có thể chính là tình huống nguy hiểm cần giữ để kiểm thử ADAS.
- **Va chạm ở ca ego minh họa:** phải thấy nhãn “xe minh họa”; không kết luận log AV2 có va chạm tương ứng.
- **CARLA bám tốc độ lệch:** mô tả “Sai lệch thực hiện”, chưa gán nguyên nhân “log sai vật lý”.

MVP tiếp tục để reviewer quyết định. Nếu sau này muốn chặn gửi duyệt hoặc vào thư viện, nhóm phải chốt mã lỗi/mức nghiêm trọng và cập nhật rules → data model → API → AGENTS trước code.

### 5.4. Báo cáo — làm sau khi có đủ dữ liệu

Thống kê theo từng nguồn kiểm chứng và từng loại tình huống: đã kiểm tra / chưa kiểm tra / chưa kết luận, số ca có cảnh báo và phân bố mã lỗi. Ghi rõ mẫu số; không cộng số mẫu vi phạm thành số kịch bản lỗi, không gộp kết quả nhiều lần chạy của cùng scenario mà thiếu quy tắc chọn job.

Không gọi tỷ lệ qua validator là precision/recall hoặc “độ chính xác vật lý ngoài đời”.

## 6. Các điểm cần nhóm xác nhận trước khi code tích hợp

| Câu hỏi | Đề xuất ban đầu |
|---|---|
| Mục tiêu là kiểm log gốc hay kịch bản sau chuyển đổi? | MVP kiểm kịch bản và khả năng thực hiện; nếu cần kiểm AV2 thô thì thêm adapter/validator đầu vào riêng. |
| esmini có được gọi ground truth không? | Gọi reference; kiểm chính reference trước khi chấm CARLA. |
| Town05 hay đường thẳng? | Giữ Town05 cho review và so tốc độ; đường thẳng là chế độ thử nghiệm sâu riêng. |
| Cảnh báo có chặn duyệt không? | Chưa chặn; giữ invariant hiện hành. |
| Ai chốt ngưỡng? | Nhóm hiệu chỉnh trên tập ca có kiểm tra tay; đặc biệt ngưỡng tracking 1,5 m/s hiện chưa phải chuẩn chứng nhận. |
| Kiểm dữ liệu đến mức nào mới kết luận? | Chốt độ phủ, actor bắt buộc và sai số đồng bộ cho phép trước khi bật trạng thái “không phát hiện vi phạm”. |

## 7. Tiêu chí kiểm chứng khi triển khai

- Ca có bước nhảy giữa kịch bản phải báo; bước đặt vận tốc khởi tạo đúng quy ước không báo nhầm.
- Reference bất hợp lý phải được nhận diện trước; không thưởng “CARLA tốt” vì bám đúng một lệnh vô lý.
- CARLA tiến trình kết thúc nhưng đứng yên/thiếu actor/thiếu dữ liệu phải không được tính là validation đạt.
- So tốc độ bằng đúng phiên bản nguồn; Town05 không tự bật so tọa độ trực tiếp.
- Cảnh báo của job mới không thay kết quả Scenario hoặc bằng chứng của job cũ; job legacy vẫn xem được.
- Bấm lỗi đưa video/2D tới đúng sự kiện sau khi đổi góc và tốc độ phát; không remount hay reset timeline.
- Giữ quyền: engineer/reviewer xem và chạy, chỉ reviewer ghi quyết định; cảnh báo MVP không tạo điều kiện chặn mới.

Tài liệu này chỉ phân tích code và đề xuất tích hợp/UI. Các số liệu tác giả công bố trong `physics_validation.md` chưa được chạy lại trong lượt làm việc này; chưa thay đổi API, schema, pipeline hoặc giao diện.

## 8. Tiến độ triển khai MVP sau khi được yêu cầu

Đã bổ sung collector trong lượt quay CARLA, artifact CSV/physics JSON, cột nullable `ReviewSimulation.physics_result`, API trả kết quả job, panel thu gọn tách nguồn esmini/CARLA, bảng RMS/max và đồ thị tốc độ theo actor. Job cũ vẫn trả null và giữ video. Lỗi kiểm chứng không đổi kết quả media hay quyền duyệt.

Điều kiện đủ dữ liệu hiện áp dụng bảo thủ: hai actor có ít nhất 10 mẫu hữu hạn; thời gian tăng; khoảng cách tick không quá 0,15 giây; dữ liệu phủ tới cuối reference với dung sai 0,15 giây; nhận diện được mốc đặt vận tốc khởi tạo. Thiếu bằng chứng trả inconclusive. Các giá trị này cần kiểm chứng trên CARLA thật và hiệu chỉnh, không phải ngưỡng khoa học đã được đánh giá.

Chưa hoàn thành: ánh xạ thời gian validator/video và thao tác tua lỗi, đánh dấu khoảng vi phạm, cursor đồ thị đồng bộ player, báo cáo tổng hợp. UI chưa bật các tính năng phụ thuộc đồng bộ chưa xác nhận. Chưa hiệu chỉnh lại ngưỡng tracking hay thêm chính sách chặn duyệt. Các phần này không được mô tả là đã hoạt động.

Kiểm chứng môi trường: production build web đạt; nhóm test validator/review đạt 46 ca; endpoint thực trả job legacy succeeded với physics_result null. Lượt triển khai chưa đo được telemetry CARLA thật do endpoint CARLA đang unavailable. Chưa rà trực quan ba viewport hay xác nhận hành vi cảm biến trong simulator. Đây là giới hạn nghiệm thu còn mở.
