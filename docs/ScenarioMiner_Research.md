# ScenarioMiner – Research tổng hợp

**Cập nhật:** 21/11/2026 (mở rộng mục 1 và mục 3) · **Phạm vi:** đối thủ, dataset, benchmark/metric và hướng phát triển.

## 1. Nghiên cứu các sản phẩm tương tự

### 1.1. Cần so sánh đúng bài toán

Các sản phẩm dưới đây đều phục vụ kiểm thử ADAS/xe tự hành bằng tình huống giao thông lấy từ dữ liệu thực. Tuy nhiên, không phải sản phẩm nào cũng nhận cùng một loại đầu vào hoặc phụ trách toàn bộ chuỗi xử lý:

`Video/cảm biến → nhận diện và theo dõi phương tiện → trajectory/object list → tìm sự kiện → mô tả scenario → mô phỏng`

**ScenarioMiner hiện làm chủ yếu từ đoạn `trajectory → sự kiện → .xosc → esmini`.** AV2 Motion đã cung cấp track, vị trí và vận tốc, nên không thể so trực tiếp với chức năng tự nhận diện phương tiện từ video của đối thủ. Cũng cần tách việc **tạo tình huống giao thông** khỏi **dựng cảnh 3D và mô phỏng cảm biến**: video có cây cối, nhà cửa không chứng minh toàn bộ cảnh đó được sinh tự động bởi cùng một công cụ.

Những nhận định dưới đây dựa trên tài liệu, video và case study công khai, **chưa phải kết quả nhóm chạy trực tiếp sản phẩm thương mại**. “Chưa thấy công bố” không có nghĩa là đối thủ không làm được.

### 1.2. Foretellix – Foretify LogIQ

**Họ đã làm được gì?** LogIQ phân tích driving logs, tìm tình huống theo những định nghĩa sẵn có hoặc do kỹ sư đặt ra. Kết quả có thể là đoạn Cut-in/Cut-out kèm thời gian, actor, các chỉ số như TTC, điều kiện pass/fail và biểu đồ để truy ngược log. Công cụ cũng tìm anomaly, tổng hợp coverage/KPI. Trong hệ sinh thái Foretify, các tình huống lấy từ log còn có thể đưa sang mô phỏng và sinh biến thể để kiểm thử.

**Ví dụ từ tài liệu hãng:** Trong một log dài 5 phút, LogIQ tìm hai Cut-in, một Cut-out và một anomaly; với từng tình huống, hãng minh họa tốc độ actor, TTC và một kiểm tra TTC tối thiểu. Điều này chứng minh họ đã có _tìm event, xác định thời gian, xem bằng chứng và phân tích KPI_, không chỉ phân loại cả đoạn log.

**Bài học cho nhóm:** ScenarioMiner không thể coi timeline, traceability, phát hiện anomaly hay đưa tình huống sang mô phỏng là tính năng mới. Điểm khác có thể theo đuổi là công bố **định nghĩa event, dữ liệu đánh giá, cách tính metric và kết quả replay** để người khác tự chạy lại. Tài liệu công khai chưa đủ để so _trực tiếp_ F1 hay sai số replay giữa LogIQ và ScenarioMiner trên cùng một bộ dữ liệu.

Nguồn: [Foretify LogIQ](https://www.foretellix.com/introducing-foretify-logiq-industry-first-scenario-based-drive-log-analysis/) · [Foretify Generate](https://www.foretellix.com/foretify-generate/) · [Ví dụ scenario curation và SDK](https://www.foretellix.com/automated-scenario-curation-ads/).

### 1.3. dSPACE – Traffic Virtualizer

**Họ đã làm được gì?** Traffic Virtualizer tự động xử lý **vehicle trajectories và object lists** được ghi nhận trong thực tế; phát hiện các tình huống theo loại scenario đã định nghĩa, trích xuất tham số rồi tạo hai dạng kết quả:

- **Replica scenario:** tái hiện một tình huống đã xảy ra trong dữ liệu.
- **Logical scenario:** mô tả tình huống bằng các tham số để có thể thay đổi vận tốc, khoảng cách… và sinh nhiều trường hợp kiểm thử.

Hãng công bố hỗ trợ **OpenSCENARIO và OpenDRIVE**. Case study với Toyota mô tả quy trình thu thập dữ liệu → gán nhãn/xử lý → Traffic Virtualizer → đưa tình huống vào môi trường kiểm thử ảo; đây là minh chứng triển khai, không chỉ là một giao diện demo.

**Lưu ý về video 3D:** Tài liệu dSPACE phân biệt Traffic Virtualizer với các thành phần liên quan như dịch vụ tạo road model OpenDRIVE, dựng digital twin 3D và AURELION để mô phỏng cảm biến. Khi đầu vào là raw sensor data, có thể cần bước gán nhãn/perception riêng. Vì thế không nên diễn giải video là “chỉ cần đưa một camera hành trình vào Traffic Virtualizer thì tự sinh trọn vẹn đường, cây, nhà và mọi actor”.

**Bài học cho nhóm:** Replica scenario, logical scenario và khả năng chạy trên simulator đều đã có trên thị trường. Nhóm nên học cách **tách mô tả sự kiện, tham số và file mô phỏng**. Đối với AV2 Motion, thứ có thể đối chiếu là độ chính xác phát hiện và tái hiện trajectory, **không phải độ đẹp của môi trường 3D**. Chưa có đủ kết quả công khai để khẳng định ScenarioMiner đạt F1/RMSE tốt hơn dSPACE.

Nguồn và video nên xem:

- [Traffic Virtualizer – trang sản phẩm và video giới thiệu](https://www.dspace.com/en/inc/home/products/sw/traffic-virtualizer.cfm)
- [Video: Generate Realistic Simulation Scenarios from Real-World Traffic Recordings](https://www.dspace.com/en/pub/home/learning-center/recordings/innovation-coffee-break/video_icb_trafficvirtualizer.cfm)
- [Toyota – From the Road to the Laboratory](https://www.dspace.com/en/pub/home/applicationfields/stories/toyota_scenario_generation.cfm)
- [Scenario Generation trong hệ sinh thái dSPACE](https://www.dspace.com/en/pub/home/applicationfields/foo/scenario_generation.cfm)

### 1.4. MathWorks – Scenario Builder / RoadRunner

**Họ đã làm được gì?** Scenario Builder hỗ trợ biến dữ liệu ghi nhận từ cảm biến thành đường, actor và quỹ đạo để dựng tình huống. RoadRunner hỗ trợ dựng/chỉnh sửa cảnh, còn RoadRunner Scenario dùng để điều khiển chuyển động actor, mô phỏng, sinh biến thể và xuất sang các định dạng như OpenSCENARIO. Như vậy, **MathWorks không chỉ có công cụ dựng tay**; họ đã hỗ trợ khai thác scenario từ dữ liệu thực.

**Có một baseline đặc biệt sát đề tài:** Hướng dẫn chính thức _Extract Key Scenario Events from Recorded Sensor Data_ trình bày cách lấy trajectory của ego và các actor, lọc đối tượng gần ego, chia trajectory theo cửa sổ thời gian rồi dùng các quy tắc trên chuyển động để phát hiện acceleration, deceleration, turn, lane change và **cut-in**. Hướng dẫn cho thấy nhóm hoàn toàn có thể xây một rule-based baseline từ đặc trưng vận tốc, gia tốc và vị trí tương đối, thay vì thêm ML ngay lập tức.

**Bài học cho nhóm:** Đây là **baseline phương pháp** khả thi nhất cho detection. Có thể viết lại bằng Python trên AV2, cố định ngưỡng và so sánh với phương pháp nhóm cải tiến trên cùng tập test. Khi chưa chạy MATLAB/RoadRunner của hãng thì gọi là _baseline triển khai theo ý tưởng MathWorks_, **không ghi là kết quả chính thức của phần mềm MathWorks**.

Nguồn: [Scenario Builder](https://www.mathworks.com/products/scenario-builder.html) · [Hướng dẫn phát hiện event từ trajectory](https://www.mathworks.com/help/driving/ug/extract-key-scenario-events-from-recorded-sensor-data.html) · [Nhập/xuất scenario trong RoadRunner](https://www.mathworks.com/solutions/automated-driving/roadrunner-scenario-tutorial/importing-exporting-scenarios.html).

### 1.5. TNO – StreetWise

**Họ đã làm được gì?** StreetWise tự động biến dữ liệu lái xe thành các **hoạt động → nhóm tình huống → tham số → thống kê**. Các scenario được lưu để tìm kiếm, phân tích phân phối tham số và tần suất xuất hiện (_exposure_), từ đó phục vụ đánh giá an toàn và tạo test case. Đây là hướng mạnh về **quản lý, thống kê và độ bao phủ của scenario**, không chỉ phát hiện một đoạn Cut-in rồi xuất file.

**Bài học cho nhóm:** Nếu làm Scenario Library, chỉ đếm số file `.xosc` chưa đủ để nói bộ kiểm thử đa dạng. Về lâu dài nên có phân phối vận tốc, khoảng cách, loại actor và điều kiện giao thông. Tuy nhiên, việc đánh giá coverage/exposure **chưa nên là yêu cầu chính của MVP** nếu nhóm mới xử lý subset nhỏ được chọn có chủ đích; subset đó không đại diện cho tần suất tình huống trong giao thông thật.

TNO đã nghiên cứu khai thác dữ liệu thực và các dạng dữ liệu khác nhau, nên không thể mặc định “StreetWise không xử lý giao thông hỗn hợp”. Khoảng trống cụ thể phải được kiểm chứng bằng thí nghiệm trên tập dữ liệu phù hợp.

Nguồn: [StreetWise](https://www.tno.nl/en/digital/smart-traffic-transport/safety-assessment-automated-driving/streetwise/) · [Nghiên cứu real-world scenario mining](https://repository.tno.nl/SingleDoc?docId=50193) · [Nghiên cứu coverage metric](https://arxiv.org/abs/2409.01139).

### 1.6. Sau khi xem đối thủ, ScenarioMiner nên khác ở đâu?

| Kết luận từ thị trường                                                                                              | Ý nghĩa với nhóm                                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Tự tìm event, trích xuất tham số và xuất scenario đã có nhiều sản phẩm làm.                                         | Đây là **chức năng nền**, không nên giới thiệu là phát minh mới.                                                                                     |
| Foretellix và TNO đã có traceability, KPI và coverage.                                                              | Chỉ thêm timeline, tag, review hoặc dashboard không tạo ra khác biệt kỹ thuật rõ ràng.                                                               |
| dSPACE và MathWorks hỗ trợ workflow phức tạp, có thể kết hợp môi trường 3D.                                         | Không cạnh tranh bằng đồ họa/Blender trong MVP; tập trung vào logic sự kiện và trajectory.                                                           |
| Chưa có kết quả công khai đầy đủ để so bốn sản phẩm trên cùng tập dữ liệu, cùng định nghĩa event và cùng simulator. | Có thể tạo **pipeline mở, đánh giá được, tái lập được**; đây là lợi thế về tính minh bạch, **không đồng nghĩa tự động tốt hơn sản phẩm thương mại**. |
| Các cách tham số hóa đơn giản có thể làm thay đổi diễn biến thật khi replay.                                        | Có hướng nghiên cứu cụ thể: **giữ đúng thời điểm và mức độ tương tác khi tái hiện Cut-in**.                                                          |
| Giao thông nhiều xe máy hoặc không có thông tin làn đáng tin cậy là bài toán khó.                                   | Có thể thử **phát hiện tương tác không phụ thuộc lane ID**, nhưng cần dataset và ground truth riêng.                                                 |

**Đề xuất thứ tự:**

1. **MVP cần có:** AV2 Motion → phát hiện event → scenario record → `.xosc` → esmini; lưu nguồn event và kết quả đánh giá. Đây là phần nền tảng, chưa phải đóng góp nghiên cứu.
2. **Một đóng góp có thể kiểm chứng:** ưu tiên nghiên cứu sâu **Cut-in** theo một trong hai hướng: (a) phát hiện tốt hơn khi thiếu lane, hoặc (b) tái hiện Cut-in giữ đúng chuyển động/khoảng cách/thời điểm mà không cần quá nhiều waypoint. Chưa chốt phương án nào trước khi thử baseline.
3. **Sau MVP:** kiểm tra trên tập drone nhiều xe máy, thống kê coverage và sinh biến thể; tích hợp Blender/3D chỉ nếu phục vụ một yêu cầu đo lường rõ ràng.

Tóm lại, **điểm mới cần là một phương pháp cải thiện có kết quả thực nghiệm**, nhóm không đặt mục tiêu bao phủ toàn bộ tính năng của các sản phẩm thương mại.

---

## 2. Dataset

Các dataset có góc nhìn khác nhau: on-board/ego-centric (AV2, Waymo), drone trajectory (SinD, AMIT-SI, VRUD, CityArtery, HetroD) và video/tracking annotation (Vehicle Tracking, UIT-ADrone). Chúng không thay thế trực tiếp cho nhau. Các mục ghi "Đã kiểm tra" được nhóm xác minh trên toàn pipeline (đọc dữ liệu → QA từng actor → detector → xuất .xosc/.xodr → replay trên esmini), các mục khác lấy từ mô tả công bố.

### 2.1 Tổng quan

| Dataset               | Nội dung chính                                                                                                                                                                                                                     | Giá trị / giới hạn cần lưu ý                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **AV2 Motion**        | 250.000 scenario, 11 giây/scenario (110 bước, 10 Hz), vị trí/heading/vận tốc, nhiều actor class, HD map vector (lane segment có quan hệ trước/sau/trái/phải, vạch qua đường).                                                      | Đã kiểm tra 8.264 scenario: 100% có track AV (ego); không có kích thước actor (phải gán mặc định theo loại); track của actor khác (perception) nhiễu và lật heading 180° ở xe chậm → cần QA trước khi tính gia tốc. Xe máy chỉ chiếm 0,3% actor. Nguồn chính cho cut-in/pedestrian crossing có ego thật; hard braking của non-ego dễ báo nhầm do nhiễu. Giấy phép CC BY-NC-SA 4.0.                                                                                                   |
| **AV2 Sensor**        | 1.000 log, khoảng 4,2 giờ; mỗi log khoảng 15 giây; LiDAR 10 Hz, 9 camera, 3D cuboid, calibration, ego pose 6-DoF và HD map.                                                                                                        | Chưa kiểm tra trực tiếp. Hữu ích cho nhánh perception và liên kết sensor–track–ego–map. Khoảng 1 TB sau giải nén; không cùng schema với AV2 Motion. RefAV/Scenario Mining là benchmark riêng trên AV2 Sensor.                                                                                                                                                                                                                                                                        |
| **Waymo Open Motion** | 103.354 segment × 20 giây ở 10 Hz, object track có kích thước 3D, map vector và trạng thái đèn theo lane; 3 lớp: vehicle, pedestrian, cyclist.                                                                                     | Đã kiểm tra: split testing / testing_interactive chỉ có 11 bước (1,1 s), tương lai bị ẩn → không dùng được cho mining hay đo replay. Phải dùng validation (9,1 s) hoặc training_20s. Schema tốt nhất cho .xosc (ego + kích thước + đèn), nhưng không có lớp xe máy riêng.                                                                                                                                                                                                            |
| **HetroD**            | Drone, khoảng 65.400 trajectory, 17,5 giờ; 69,9% VRU; có scooter/xe máy, người đi bộ; hỗ trợ OpenDRIVE. Tình huống: hook-turn, overtaking, queue cutting, congested crossing.                                                      | Chưa kiểm tra trực tiếp. Giá trị cao cho transfer sang giao thông hỗn hợp. 69,9% là VRU tổng hợp, không phải tỷ lệ xe máy. Không có ego on-board.                                                                                                                                                                                                                                                                                                                                    |
| **AMIT-SI**           | UAV tại 6 giao lộ có đèn ở Đài Loan, xe máy chiếm ưu thế; 10 Hz; vị trí điểm đầu/đuôi xe, kích thước, tốc độ; đèn theo từng hướng rẽ; vạch dừng/vạch xuất; ảnh nền.                                                                | Đã kiểm tra giao lộ A01 (4 video, 1h17m): xe máy chiếm 60% actor (65% xe cơ giới đang chạy) – gần bối cảnh Việt Nam nhất trong các dataset đủ chất lượng. Hạn chế: mã class (c, m, p, t, b, u, h) không được giải thích trong file (nhóm suy luận từ kích thước); cột Acceleration không tin được (tính lại từ vị trí); không có bản đồ làn (.xodr phải dựng xấp xỉ). Public, CC BY-NC 4.0.                                                                                          |
| **VRUD**              | Drone tại khu dân cư đô thị (Thâm Quyến, Trường Xuân); bản kiểm kê 11/2026: 3 site, 151 bản ghi, 8,5 giờ, 30.554 trajectory, 74,4% VRU; 4K/30 Hz; OpenDRIVE cho mọi site; tình huống trích sẵn theo VTTC/PET.                      | Đã nhận và kiểm tra 2 site (64 bản ghi, 3h42m): dữ liệu rất sạch; heading là phương vị la bàn, cột width thực chất là chiều dài; cột laneId có nhưng trống; .xodr có sẵn, khớp quỹ đạo. Xe máy 34% actor, tốc độ thấp (trung vị 3,4 m/s) → nhiều pedestrian crossing, rất ít hard braking. Có nhãn tình huống của nhóm tác giả để đối chiếu. Không kèm video gốc. Truy cập phải điền form đăng ký. (Số liệu cũ trong preprint – 4 giờ, 87% VRU – đã được thay bằng bản kiểm kê mới.) |
| **SinD**              | Drone tại giao lộ có đèn ở Trung Quốc; khoảng 7 giờ, hơn 13.000 road users; quỹ đạo đã làm mượt 10 Hz (gốc 29,97 fps); 7 loại actor; pha đèn theo frame; bản đồ Lanelet2. v2 bổ sung nhiều thành phố, semantic label và toolchain. | Đã kiểm tra 4 bản ghi mẫu public (1h20m): có kích thước, heading, gia tốc; bản đồ Lanelet2 khớp quỹ đạo 90–95% (Chongqing chỉ 48%); mỗi bản đồ dùng quy ước vạch qua đường khác nhau. Bản Tianjin có nhãn vi phạm đèn đỏ/vàng và hướng đi → dùng được làm ground truth. Bản đầy đủ phải gửi email xin.                                                                                                                                                                               |
| **UIT-ADrone**        | 51 video drone, khoảng 6,5 giờ/206.194 frame, tại các vòng xuyến TP.HCM; 10 loại sự kiện bất thường.                                                                                                                               | Chưa kiểm tra trực tiếp. Gần bối cảnh Việt Nam; hữu ích cho perception/anomaly detection. Không có trajectory theo mét, HD map hay ego pose → phải tracking, hiệu chỉnh camera và quy đổi tọa độ trước khi sinh .xosc.                                                                                                                                                                                                                                                               |
| **CityArtery**        | UAV tại Đông Quan (Trung Quốc), trục đô thị khoảng 1 km với 2–3 giao lộ có đèn; 14.490 trajectory; 3 drone, 4 ngày.                                                                                                                | Đã kiểm tra bản đầy đủ (public, CC BY 4.0): chỉ thư mục Processed Data dùng được – tọa độ mét (hệ SUMO), có lane_id cho mọi điểm, nhưng chỉ ~1 Hz (phải nội suy, gia tốc chỉ gần đúng), không có heading/kích thước, không kèm file bản đồ; "signal timing" chỉ là phase plan tĩnh. Thư mục Intersection_trajectory trùng byte-by-byte giữa 3 giao lộ ngay tại nguồn và có file hỏng. Xe máy ~11%; có nhiều "người đi bộ" chạy tốc độ xe đạp (nhiều khả năng xe đạp điện).           |

### 2.2 Kết quả chạy pipeline trên dữ liệu đã có

Chạy toàn bộ dữ liệu trên máy (`python -m scenario_probe.stats`). Số tình huống là **ứng viên do detector theo luật phát hiện**, chưa đo precision/recall bằng nhãn tay. Detector không phụ thuộc ego: xe chủ thể có thể là bất kỳ xe cơ giới nào.

| Dataset       | Scene     | Thời lượng | Cut-in    | Hard braking | Pedestrian crossing | Xe máy / actor |
| ------------- | --------- | ---------- | --------- | ------------ | ------------------- | -------------- |
| AV2 Motion    | 8.264     | 25h15m     | 290       | 2.870        | 262                 | 0,3%           |
| SinD (mẫu)    | 4         | 1h20m      | 29        | 39           | 81                  | 11,5%          |
| AMIT-SI (A01) | 4         | 1h17m      | 106       | 19           | 79                  | 60,0%          |
| VRUD (2 site) | 64        | 3h42m      | 50        | 2            | 393                 | 33,9%          |
| CityArtery    | 5         | 1h08m      | 1.154     | 202          | 421                 | 10,9%          |
| VNTraffic     | 1         | 17 s       | 2         | 0            | —                   | 58,7%          |
| **Tổng**      | **8.342** | **32h43m** | **1.631** | **3.132**    | **1.236**           | 2,9%           |

- **Replay trên esmini:** 14 scene mẫu (đủ 6 dataset) chạy được; sai số vị trí so với log ≤ 0,3 m ở 13/14 scene (VNTraffic 0,7 m).
- **Bản đồ `.xodr`:** VRUD có sẵn; SinD và AV2 sinh tự động từ bản đồ gốc (chưa có kết nối làn/giao lộ); AMIT dựng xấp xỉ; CityArtery và VNTraffic không có bản đồ (chỉ mặt nền phẳng).
- **Lane ID trên quỹ đạo:** chỉ CityArtery có; AV2, SinD, VRUD có ID làn trong bản đồ nên phải tự khớp quỹ đạo với bản đồ.

### 2.3 Truy cập và giấy phép

| Dataset             | Truy cập                                         | Giấy phép                                              |
| ------------------- | ------------------------------------------------ | ------------------------------------------------------ |
| AV2 Motion / Sensor | Tải công khai                                    | CC BY-NC-SA 4.0                                        |
| Waymo Open Motion   | Đăng ký tài khoản, đồng ý điều khoản             | Waymo Dataset License (phi thương mại)                 |
| SinD                | Mẫu public trên GitHub; bản đầy đủ gửi email xin | Repo: CC0 1.0; bản đầy đủ theo điều khoản khi được cấp |
| AMIT-SI             | Tải công khai (NYCU Dataverse)                   | CC BY-NC 4.0                                           |
| VRUD                | Điền form đăng ký, nhóm tác giả gửi link         | "For research use" – điều khoản theo gói được cấp      |
| CityArtery          | Tải công khai (Mendeley Data)                    | CC BY 4.0                                              |
| HetroD, UIT-ADrone  | Chưa kiểm tra                                    | Chưa kiểm tra                                          |

### 2.4 Vai trò đề xuất trong ScenarioMiner

1. **AV2 Motion – nguồn chính:** có ego thật, nhiều dữ liệu, HD map; dùng cho cut-in và pedestrian crossing. Cần QA chống nhiễu cho track non-ego.
2. **SinD và VRUD – nguồn có nhãn đối chiếu:** SinD có nhãn vi phạm đèn; VRUD có nhãn tình huống của nhóm tác giả và `.xodr` sẵn. Hợp cho pedestrian crossing và tương tác VRU.
3. **AMIT-SI và VRUD – kiểm tra giao thông nhiều xe máy** (gần Việt Nam nhất). Cần thống nhất định nghĩa cut-in cho xe máy và ngưỡng cho giao thông tốc độ thấp.
4. **CityArtery – bổ trợ** cho trục đô thị nhiều làn (cut-in), nhưng 1 Hz nên không dùng để đánh giá hard braking.
5. **Waymo – tổng quát hóa on-board**, sau khi tải split `validation`/`training_20s`.
6. **Vehicle Tracking (VNTraffic), UIT-ADrone – nhánh perception** và minh họa bối cảnh Việt Nam; muốn dùng cho mining cần hiệu chỉnh camera thật (≥ 4 cặp điểm ảnh ↔ tọa độ thực).

### Link tải và trang mô tả

- [AV2 overview](https://www.argoverse.org/av2.html) · [AV2 Motion guide](https://argoverse.github.io/user-guide/datasets/motion_forecasting.html) · [AV2 Sensor guide](https://argoverse.github.io/user-guide/datasets/sensor.html)
- [Waymo Open Dataset](https://waymo.com/open/about/) · [Waymo Motion](https://waymo.com/open/data/motion/)
- [HetroD](https://hetroddata.github.io/HetroD/) · [AMIT-SI Dataverse](https://dataverse.lib.nycu.edu.tw/dataset.xhtml?persistentId=doi:10.57770/2SFJ2G)
- [VRUD paper](https://arxiv.org/abs/2604.01134) · [VRUD project](https://zzi4.github.io/VRUD/) · [SinD repository](https://github.com/SOTIF-AVLab/SinD)
- [UIT-ADrone](https://uit-together.github.io/datasets/UIT-ADrone/) · [CityArtery](https://data.mendeley.com/datasets/ftzzmh2cmt) · [Vehicle Tracking Dataset](https://zenodo.org/records/18195750)

## 3. Benchmark và metric

### 3.1. Đánh giá đúng ba câu hỏi khác nhau

ScenarioMiner cần được đánh giá theo ba phần liên tiếp, vì **file `.xosc` chạy được không có nghĩa là tình huống được tái hiện đúng**.

| Phần đánh giá                                               | Câu hỏi cần trả lời                                                              | Metric chính                                                                      |
| ----------------------------------------------------------- | -------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| **Phát hiện sự kiện (Detection)**                           | Tìm đúng Cut-in/Hard Braking/Pedestrian Crossing, đúng actor và thời điểm không? | Event-level Precision, Recall, F1; Temporal IoU                                   |
| **Tính hợp lệ và khả năng chạy (Validity & Executability)** | `.xosc` có đúng chuẩn và esmini có chạy đến hết không?                           | Schema Validity Rate; Simulation Success Rate                                     |
| **Độ khớp khi tái hiện (Replay Fidelity)**                  | Chuyển động và tương tác trong mô phỏng có giống dữ liệu gốc không?              | Position RMSE, Velocity RMSE, sai số thời điểm event, sai số khoảng cách gần nhất |

Hai phần cuối cùng cùng đánh giá **Scenario Generation**, nhưng khác bản chất: _Validity/Executability_ là kiểm tra kỹ thuật dạng đạt/không đạt; _Replay Fidelity_ đo **chất lượng nội dung được sinh** bằng sai số so với trajectory thật. Không nên gộp cả hai thành một chỉ số mơ hồ như “Generation Accuracy”.

### 3.2. Bộ dữ liệu và ground truth

**Dữ liệu chính:** AV2 Motion Forecasting, chọn subset từ những split có ground truth trajectory. Mỗi scene có các track theo thời gian, dùng để phát hiện event và làm dữ liệu tham chiếu cho replay. Các class cần đánh giá phải có đủ mẫu thật; riêng Pedestrian Crossing cần kiểm tra sớm số pedestrian và số event đủ điều kiện.

**Đề xuất gán nhãn:**

- **Tối thiểu ban đầu: 50 scene được rà soát đầy đủ**, không phải chỉ xác nhận 50 event mà detector đã tìm ra. Một scene có thể có 0, 1 hoặc nhiều event; không có event cũng là dữ liệu cần để đo false positive. Nếu một lớp có quá ít positive, mở rộng subset và công bố giới hạn.
- Với mỗi event: lưu `scene_id`, `event_type`, `start_time`, `end_time`, `ego_id`, `target_id` (và actor liên quan khác nếu cần); đánh dấu trường hợp không rõ ràng hoặc bị cắt tại đầu/cuối cửa sổ 11 giây.
- Viết hướng dẫn gán nhãn trước: Cut-in phải nêu thế nào là **đi vào vùng di chuyển phía trước ego**; Hard Braking phải chốt actor và ngưỡng giảm tốc; Pedestrian Crossing phải phân biệt _đã cắt qua vùng chuyển động_ với _chỉ đứng gần đường_. Không thay đổi định nghĩa sau khi xem điểm test.
- Có ít nhất một người khác kiểm tra chéo một phần nhãn. Không dùng prediction của **Ours** làm ground truth chỉ vì nó trông hợp lý.
- Tách **development/tuning** khỏi **test** theo `scene_id` trước khi chỉnh ngưỡng; tránh một scene hoặc phiên bản trùng lặp xuất hiện ở cả hai tập. Công bố danh sách ID, số scene và số positive/negative mỗi lớp.

### 3.3. Benchmark phát hiện event

**Baseline đề xuất:** detector rule-based có thể tái lập bằng Python; lấy cảm hứng từ ví dụ MathWorks: lọc vùng gần ego, tính chuyển động dọc/ngang, vận tốc, gia tốc, chia đoạn thời gian rồi kiểm tra điều kiện Cut-in/Braking/Crossing. Dùng cùng dữ liệu và cùng định nghĩa event với phương pháp cải tiến.

**Quy tắc tính điểm:** Một prediction là **TP** khi đúng `scene_id`, `event_type`, actor liên quan và khoảng thời gian có **Temporal IoU ≥ 0,5** (ngưỡng đề xuất, cần chốt trước khi test). Mỗi nhãn thật chỉ được ghép với **một** prediction; dự đoán trùng, sai actor hoặc sai thời gian là FP; nhãn thật chưa được ghép là FN. Có thể báo cáo thêm kết quả ở các ngưỡng tIoU khác để xem detector có nhạy với ngưỡng không.

- `Precision = TP / (TP + FP)`: trong các event tìm được, bao nhiêu event đúng?
- `Recall = TP / (TP + FN)`: trong các event được gán nhãn, tìm thấy bao nhiêu?
- `F1 = 2 × Precision × Recall / (Precision + Recall)`.
- `Temporal IoU = thời lượng giao / thời lượng hợp` của hai khoảng `[start, end]`.
- `Boundary MAE (s)`: sai số tuyệt đối của mốc bắt đầu và kết thúc trên các event được ghép đúng.

Báo cáo **từng event type** kèm TP/FP/FN và số ground-truth positive, sau đó mới tổng hợp macro F1. Nếu không có đủ ground truth cho một lớp thì ghi **chưa đánh giá được**, không tự điền F1 bằng 0 hoặc 100%.

### 3.4. Đánh giá tính hợp lệ và khả năng chạy của `.xosc`

Đây là **kiểm thử tính đúng kỹ thuật của đầu ra**, tương tự kiểm tra chương trình sinh ra có biên dịch/chạy được; không đo scenario có giống thực tế hay không.

| Bước                    | Điều kiện đạt                                                                                              | Metric                                                                              |
| ----------------------- | ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| **XML/Schema**          | XML parse được, đúng XSD của phiên bản OpenSCENARIO chọn dùng                                              | `Schema Validity Rate = số file qua schema check / tổng file được tạo`              |
| **Kiểm tra tham chiếu** | Actor, action, trigger, file road và tham chiếu cần thiết tồn tại, nhất quán                               | Tỷ lệ file qua các check quy định; có thể tích hợp ASAM Quality Checker khi khả thi |
| **Chạy esmini**         | Simulator load được, thực thi đến thời điểm kết thúc định nghĩa và không báo lỗi nghiêm trọng theo quy ước | `Simulation Success Rate = số file chạy đạt / tổng file được tạo và đem thử`        |

Cần ghi **cả tử số, mẫu số và nguyên nhân lỗi**. Nếu muốn báo cáo tỷ lệ chạy thành công **chỉ trên các file đã qua schema check**, ghi đây là một tỷ lệ _có điều kiện_, không thay thế tỷ lệ trên tất cả file được tạo. Cố định phiên bản OpenSCENARIO, esmini, road model, timestep và lệnh chạy.

**Ví dụ:** 100 file được sinh, 96 file đúng schema, 90 file chạy hoàn tất ⇒ Schema Validity Rate = 96%; Simulation Success Rate = 90%. Chưa thể suy ra 90 file đó tái hiện đúng tình huống.

Tham khảo: [ASAM Quality Checker](https://www.asam.net/standards/asam-quality-checker/) · [esmini – command reference và xuất trace](https://esmini.github.io/command-reference.html).

### 3.5. Đánh giá độ khớp khi tái hiện (Replay Fidelity)

Đây là phần **đang thiếu nếu chỉ đánh giá F1 và tỷ lệ file chạy thành công**. Sau khi esmini chạy, xuất trajectory của ego và các actor rồi so với trajectory gốc trong AV2, sau khi thống nhất tọa độ, đơn vị, actor ID, mốc thời gian và cách nội suy/tần số lấy mẫu.

| Metric                         | Đo cái gì?                                                  | Dùng khi nào?                              |
| ------------------------------ | ----------------------------------------------------------- | ------------------------------------------ |
| **Position RMSE (m)**          | Sai số vị trí `(x, y)` theo thời gian                       | Metric chính cho replay                    |
| **Velocity RMSE (m/s)**        | Sai số vận tốc/tốc độ theo thời gian                        | Kiểm tra braking và biến thiên chuyển động |
| **Heading MAE (độ)**           | Sai số góc hướng xe (tính vòng tròn, không trừ góc thẳng)   | Hữu ích cho Cut-in/turn                    |
| **Event Timing Error (s)**     | Thời điểm bắt đầu/kết thúc maneuver lệch bao nhiêu          | Đo đúng diễn biến sự kiện                  |
| **Minimum-distance Error (m)** | Khoảng cách nhỏ nhất giữa cặp actor tương tác sai bao nhiêu | Ưu tiên cho Cut-in/Crossing                |

Với `N` mốc thời gian đã đồng bộ, công thức Position RMSE 2D là:

`RMSE_pos = sqrt( sum_t [(x_sim - x_gt)^2 + (y_sim - y_gt)^2] / N )`.

Khoảng cách giữa hai actor phải được định nghĩa nhất quán (ví dụ khoảng cách tâm hoặc khoảng hở giữa hai bounding box, không trộn hai cách). TTC/THW có thể báo cáo thêm nếu điều kiện vật lý khiến chúng có nghĩa, **không bắt buộc** cho mọi event. Nên báo cáo sai số **theo actor, theo scene/event**, rồi mới tổng hợp để tránh một scene dài hoặc nhiều actor lấn át phần còn lại.

**Quan trọng:** Nếu `.xosc` chép nguyên trajectory gốc thành nhiều waypoint có thời gian thì RMSE thấp là kết quả dễ dự đoán; nó chứng minh export/replay đáng tin, **không chứng minh cách tham số hóa tốt**. Muốn tạo đóng góp nghiên cứu cần thử cách biểu diễn gọn hơn nhưng vẫn bảo toàn những thời điểm/quãng cách quan trọng.

**Công trình tham chiếu gần nhất:** [ConScenD (highD → OpenSCENARIO → CARLA/esmini)](https://arxiv.org/abs/2103.09772) báo cáo RMSE vị trí ngang trung bình **0,40 m cho Cut-in**, và RMSE vận tốc **4,49 km/h cho các tình huống braking** theo protocol của tác giả. Đây là bằng chứng Replay Fidelity có thể đo định lượng, **không phải ngưỡng chuẩn** và **không dùng để so trực tiếp** với AV2 khi khác dữ liệu/định nghĩa/cách mô phỏng.

Tham khảo cách ghi trajectory: [esmini use cases](https://esmini.github.io/use-cases.html) (ví dụ `--record` và công cụ chuyển thành CSV) hoặc `--csv_logger` theo phiên bản esmini.

### 3.6. Baseline vs Ours: nhóm sẽ chứng minh khác biệt bằng cách nào?

Chưa cần chốt một thuật toán cải tiến trong file research. Nhưng phải xác định **thực nghiệm tương ứng với từng hướng nghiên cứu**:

| Nếu nhóm chọn hướng...                        | Baseline chạy trên cùng tập test                                                                      | Ours cần chứng minh                                                                                                                                     |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Cut-in detection không quá phụ thuộc làn**  | Rule-based dùng lane/độ lệch ngang hoặc quy tắc theo MathWorks                                        | F1, Recall và tIoU tốt hơn khi thiếu/sai lane; nêu rõ điều kiện khó và không đánh đồng với giao thông Việt Nam                                          |
| **Tái hiện Cut-in ít mất đặc điểm nguy hiểm** | (A) Replay nhiều waypoint gốc để kiểm tra pipeline; (B) Giảm waypoint đều hoặc dùng maneuver đơn giản | Với **cùng số waypoint/tham số**, giảm sai số trajectory, thời điểm và minimum gap; kiểm tra không chỉ giảm file size bằng cách đánh đổi sai số quá lớn |

Cả baseline và Ours phải dùng **cùng scene, cùng actors, cùng quy trình đánh giá và phiên bản esmini**. Nếu nghiên cứu replay, nên lấy event GT đã xác minh làm đầu vào cho hai phương pháp sinh scenario để không lẫn lỗi detector với lỗi generator.

Có thể bổ sung _end-to-end success rate_: số event GT được **phát hiện đúng → xuất file hợp lệ → chạy được → replay đạt ngưỡng đã chốt**, chia tổng số event GT. Chỉ dùng khi nhóm đã định nghĩa tiêu chí replay trước; không thay thế ba bảng metric riêng.

### 3.7. Chọn metric theo ưu tiên MVP

| Ưu tiên                              | Bắt buộc cho phần nào?              | Metric / bằng chứng                                                                                                             |
| ------------------------------------ | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **P0**                               | Detection cả ba event (nếu đủ nhãn) | TP/FP/FN, Precision, Recall, F1; tIoU để ghép event                                                                             |
| **P0**                               | Sinh `.xosc` và chạy esmini         | Số file được tạo, Schema Validity Rate, Simulation Success Rate, log lỗi                                                        |
| **P0 – đánh giá sâu ít nhất Cut-in** | Replay                              | Position RMSE và Event Timing/Minimum-distance Error trên những scene đã chạy và có GT phù hợp                                  |
| **Khi chọn hướng cải tiến**          | Comparative experiment              | Bảng `Baseline vs Ours` cùng protocol; chỉ tiêu chính tùy hướng                                                                 |
| **Để sau**                           | Mở rộng hệ thống                    | HOTA-Temporal, ECE/Brier, coverage theo ODD, phân phối biến thể, throughput; chỉ đưa vào khi có nhu cầu và ground truth phù hợp |

**Giới hạn phải công bố:** Số scene, số positive mỗi class, cách chọn subset, điều kiện gán nhãn, lỗi xuất file, trường hợp không chạy được và các scene/event bị cắt bởi cửa sổ dữ liệu. Không đặt ngưỡng thành công quá đẹp trước khi chạy baseline; nhưng **phải chốt metric, mẫu số và protocol trước khi chạy test**.

**Tài liệu cần giữ để tái lập:** Danh sách scene ID, nhãn tay, định nghĩa event, detector config/threshold, script đánh giá, generator version, OpenSCENARIO/esmini version, lệnh chạy và CSV/trace output.

---

## 4. Hướng phát triển ScenarioMiner

### 4.1. Product positioning

ScenarioMiner hướng đến một công cụ Scenario Mining có phạm vi tập trung, có khả năng khai thác dữ liệu giao thông thực, tạo scenario có thể kiểm tra và replay trên simulator.

Thay vì cạnh tranh bằng số lượng tính năng với các nền tảng thương mại, ScenarioMiner tập trung vào:

- Khả năng đánh giá minh bạch và tái lập ở từng công đoạn.
- Khả năng tùy biến cho các dataset và dạng giao thông mục tiêu.
- Khả năng triển khai nội bộ, giảm phụ thuộc vào license thương mại đối với những workflow nằm trong phạm vi hỗ trợ.

Đối tượng sử dụng hướng đến là các nhóm phát triển ADAS/AV, kỹ sư kiểm thử và doanh nghiệp có nhu cầu khai thác driving logs để xây dựng scenario test.

### 4.2. Định hướng thiết kế và kỹ thuật

1. **Pipeline mở, tái lập:** chạy được trên dataset công khai; công bố config, annotation guideline, schema, script đánh giá và kết quả.
2. **Bằng chứng cho từng scenario:** lưu source log/frame/time range, actor liên quan, tham số, confidence, map/version, `.xosc`, kết quả QC, simulator log và replay error. Reviewer truy ngược được về dữ liệu gốc.
3. **IR có schema và compiler xác định:** chuyển track/map thành canonical scenario record (JSON), sau đó dùng template/compiler sinh `.xosc`. LLM chỉ hỗ trợ diễn giải/tag/review, không tự viết XML tùy ý.
4. **Đo replay fidelity riêng:** tách `XML Valid`, `QC Passed`, `Simulation Passed` và `Replay Fidelity`. Chạy được không đồng nghĩa tái hiện đúng.
5. **Mixed-traffic robustness:** khai thác tương tác bằng relative trajectory, gap, hướng chuyển động và vùng xung đột; không phụ thuộc hoàn toàn vào lane ID. Kiểm tra transfer trên HetroD, AMIT-SI, VRUD hoặc SinD.
6. **Human-in-the-loop có ưu tiên:** hiệu chuẩn confidence trên tập nhãn; đưa ca bất định/rủi ro cao lên đầu review queue; lưu feedback của reviewer.
7. **Coverage và biến thể có căn cứ:** lưu phân phối tham số từ dữ liệu thật, sinh biến thể trong miền hợp lý, đo coverage/diversity thay vì chỉ đếm file `.xosc`.

**Định vị đề xuất:** _ScenarioMiner là pipeline mở để khai thác scenario từ driving data, chuyển chúng thành OpenSCENARIO có thể kiểm tra và chạy mô phỏng, đồng thời cung cấp bằng chứng truy vết và độ khớp tái hiện cho từng scenario._

**Ưu tiên triển khai:** P0 dùng AV2 Motion, tập trung một hoặc hai loại scenario và hoàn thiện `IR → .xosc → QC → esmini → replay metrics`. P1 kiểm tra transfer trên một dataset drone nhiều xe máy (AMIT-SI hoặc HetroD); xem đây là đánh giá tương tác đa tác nhân, không thay thế ego-centric evaluation. P2 dùng UIT-ADrone/Vehicle Tracking Dataset cho perception/tracking sau khi xử lý calibration và quy đổi tọa độ.
