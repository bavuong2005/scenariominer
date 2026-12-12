# ADAS-24 ScenarioMiner
## Product Requirements Document (PRD)

| Thuộc tính | Nội dung                                                                     |
|---|------------------------------------------------------------------------------|
| Phiên bản | 1.3                                                                          |
| Trạng thái | Draft for team review                                                        |
| Thời gian triển khai | **4 tuần**                                                                   |
| Quy mô nhóm | 4 thành viên                                                                 |
| Phương pháp | Agile / Kanban tinh gọn                                                      |
| Sản phẩm | ScenarioMiner – Real-world Driving Scenario Mining & OpenSCENARIO Generation |

> **Implementation baseline:** HTML wireframe là chuẩn UI. MVP hỗ trợ AV2 val/train và dataset nội bộ có quyền truy cập qua đường dẫn được cấu hình; PII phải được ẩn danh trước khi chạy. MVP ban đầu dùng ba event types và esmini; **bản hiện tại (detector 4.4.0, 12/2026) có năm event types**, thêm Xe ngược chiều lấn làn (`oncoming_intrusion`) và Cut-out (`cut_out`). Luật chi tiết ở `docs/rules.md` (R54, R57–R62).

> **Hàng duyệt:** sau khi kỹ sư gửi một scenario thật, reviewer có thể chọn esmini hoặc CARLA để chạy lại scenario đó. Một job CARLA ghi đồng bộ ba góc chase, driver và top trên đường đi kèm scenario; reviewer trình chiếu đồng thời các góc với cùng điều khiển phát. Nút phóng to yêu cầu fullscreen trình duyệt ngay; tab và phím K đổi góc tại cùng thời điểm, Space phát/tạm dừng, hai phím mũi tên tua 1 giây. esmini mở viewer local với preset camera ban đầu.

## 1. Tổng quan

### 1.1. Bối cảnh và vấn đề

Dữ liệu lái xe thực chứa nhiều tình huống có giá trị kiểm thử ADAS và xe tự hành, chẳng hạn như xe chuyển làn cắt ngang (Cut-in), phanh gấp (Hard Braking) và người đi bộ băng qua đường (Pedestrian Crossing).

Tuy nhiên, log lái xe thường khó tái sử dụng trực tiếp. Kỹ sư phải tìm đoạn dữ liệu phù hợp, xác định các đối tượng và thời điểm liên quan, tính toán tham số rồi chuyển đổi thành kịch bản mô phỏng.

### 1.2. Giải pháp

**ScenarioMiner** là ứng dụng web hỗ trợ tự động khai thác tình huống giao thông từ dữ liệu lái xe, chuyển đổi chúng thành scenario có cấu trúc và sinh tệp ASAM OpenSCENARIO (`.xosc`) để kiểm tra bằng esmini.

Kỹ sư có thể xem, chỉnh sửa, gắn tag và gửi scenario cho reviewer phê duyệt trước khi đưa vào thư viện dùng chung.

### 1.3. Giá trị cốt lõi

- Giảm thời gian tìm kiếm và mô tả tình huống từ dữ liệu thô.
- Tự động trích xuất sự kiện và tham số chuyển động.
- Chuyển dữ liệu thực thành kịch bản mô phỏng có cấu trúc.
- Quản lý, tìm kiếm và tái sử dụng scenario tập trung.
- Có Human-in-the-Loop (HITL) để kiểm soát chất lượng.

### 1.4. Phạm vi và giới hạn

Sản phẩm là công cụ hỗ trợ tạo và quản lý kịch bản kiểm thử trong môi trường mô phỏng. Không điều khiển xe thật, không thay thế hệ thống ADAS và không khẳng định subset dữ liệu được chọn phản ánh tần suất sự kiện ngoài đời thực.

## 2. Mục tiêu MVP và tiêu chí thành công

Trong 4 tuần, nhóm cần hoàn thành một luồng demo đầu-cuối:

1. Đọc được subset của **Argoverse 2 Motion Forecasting** hoặc dataset nội bộ được cấp quyền.
2. Chuẩn hóa dữ liệu trajectory về schema nội bộ.
3. Phát hiện năm loại sự kiện: Cut-in, Hard Braking, Pedestrian Crossing, Oncoming Intrusion và Cut-out (hai loại sau thêm từ detector 4.1.0).
4. Trích xuất khoảng thời gian, actor và các tham số quan trọng.
5. Sinh file OpenSCENARIO `.xosc` cho cả năm loại sự kiện.
6. Kiểm tra XML và chạy thử scenario bằng esmini trong phạm vi hỗ trợ.
7. Có Scenario Library với tìm kiếm, tag và bộ lọc cơ bản.
8. Có authentication với ba tài khoản Admin / Engineer / Reviewer và quy trình HITL; quyền được cưỡng chế ở backend.
9. Có bộ nhãn tay và báo cáo Precision / Recall theo từng loại sự kiện.
10. Có tài liệu cài đặt và kịch bản demo.

### 2.1. Chỉ số nghiệm thu

Đánh giá theo ba phần: **phát hiện đúng sự kiện**, **tạo kịch bản chạy được** và **tái hiện đúng diễn biến trong log gốc**. Các chỉ số về giao diện và quy trình duyệt được kiểm thử riêng, không dùng để kết luận thuật toán tốt hơn.

| Phần | Chỉ số | Ý nghĩa |
|---|---|---|
| Phát hiện sự kiện | Precision, Recall, F1 theo từng loại | Tìm đúng bao nhiêu sự kiện và bỏ sót bao nhiêu sự kiện |
| Xác định thời gian | Temporal IoU; sai số thời điểm bắt đầu/kết thúc | Đo đoạn thời gian phát hiện có khớp nhãn tay không |
| Sinh kịch bản | Tỷ lệ file hợp lệ; tỷ lệ esmini chạy thành công | Phân biệt file đúng định dạng với file chạy được |
| Tái hiện kịch bản | Sai số vị trí và thời điểm sự kiện; sai số khoảng cách gần nhất khi phù hợp | Kiểm tra kết quả mô phỏng có giữ được diễn biến quan trọng trong log gốc không |
| Truy vết | 100% scenario được duyệt liên kết về scene/event nguồn | Kiểm tra nguồn gốc từng scenario |
| Nghiệp vụ | Kiểm thử luồng duyệt và tìm kiếm/lọc | Kiểm tra chức năng web hoạt động đúng |

**Mức độ ưu tiên:** Precision/Recall/F1 và tỷ lệ chạy esmini là yêu cầu cho cả năm loại sự kiện; loại có quá ít mẫu (Oncoming Intrusion, Cut-out) chỉ báo cáo số mẫu, không kết luận. Đo sai số tái hiện được thực hiện trước trên **Cut-in** (hoặc một loại sự kiện khác nếu nhóm chốt lại), không buộc các loại sự kiện phải có cùng độ sâu nghiên cứu.

Chưa đặt trước mục tiêu Precision, Recall hay sai số tái hiện khi chưa đo baseline trên dữ liệu thật. Mỗi kết quả phải có số mẫu, cách lấy mẫu, phiên bản cấu hình và giới hạn đánh giá. Chi tiết ở Mục 12.

## 3. Khảo sát sản phẩm tương tự và hướng phát triển của ScenarioMiner

### 3.1. Các sản phẩm đã có trên thị trường

Việc khai thác tình huống giao thông từ dữ liệu lái xe để đưa vào mô phỏng không phải bài toán mới. Nhóm khảo sát bốn giải pháp có chức năng gần với ScenarioMiner, tập trung vào ba câu hỏi: dữ liệu đầu vào là gì, sản phẩm tạo được kết quả gì và phần nào có thể làm cơ sở để nhóm xác định hướng phát triển.

**Foretellix – Foretify LogIQ**

Foretify LogIQ phân tích log lái xe để tìm các tình huống theo thư viện định nghĩa có sẵn hoặc do người dùng tự đặt. Công cụ xác định những tình huống như cut-in, trích xuất các tham số (vận tốc, TTC...), kiểm tra KPI, đánh giá mức độ bao phủ và hỗ trợ kỹ sư xem lại đoạn log liên quan. Kết hợp với các công cụ khác trong Foretify, scenario có thể được tái tạo trong mô phỏng và sinh thêm biến thể để kiểm thử.

Như vậy, **tự phát hiện sự kiện, gắn KPI, hiển thị log và sinh biến thể đều đã có trên thị trường**. Nhóm không nên xem đây là điểm mới chỉ vì ScenarioMiner cũng làm được. Tài liệu công khai chưa đủ để nhóm trực tiếp kiểm tra độ chính xác của LogIQ trên cùng dữ liệu, nên cũng không thể kết luận thuật toán của mình tốt hơn.

Nguồn: [Foretify LogIQ](https://www.foretellix.com/introducing-foretify-logiq-industry-first-scenario-based-drive-log-analysis/).

**dSPACE – Traffic Virtualizer**

Traffic Virtualizer xử lý dữ liệu ghi nhận, đặc biệt là quỹ đạo phương tiện và danh sách đối tượng đã được nhận diện (*object list*), để tìm tình huống giao thông, trích xuất tham số và tạo kịch bản chạy lại (*replay scenario*) hoặc kịch bản có thể thay đổi tham số (*logical scenario*). Hệ sinh thái dSPACE hỗ trợ OpenSCENARIO/OpenDRIVE, tạo mô hình đường từ dữ liệu cảm biến và chạy mô phỏng trong các công cụ như AURELION.

Điều cần phân biệt khi xem video demo: **hình ảnh 3D có đường, cây, nhà và phương tiện không có nghĩa Traffic Virtualizer tự biến một video camera thành toàn bộ thế giới 3D**. Dữ liệu quỹ đạo, mô hình đường, dựng môi trường 3D và mô phỏng cảm biến có thể do các công cụ hoặc dịch vụ khác nhau đảm nhiệm. Đối với ScenarioMiner đang dùng AV2 Motion (quỹ đạo và bản đồ), phần so sánh sát nhất là *phát hiện tình huống → tạo kịch bản → chạy lại*, không phải độ đẹp của cảnh 3D.

Nguồn: [Traffic Virtualizer](https://www.dspace.com/en/inc/home/products/sw/traffic-virtualizer.cfm), [Scenario Generation](https://www.dspace.com/en/pub/home/applicationfields/foo/scenario_generation.cfm) (trang Traffic Virtualizer có video giới thiệu).

**MathWorks – Scenario Builder / RoadRunner**

Scenario Builder có thể khai thác dữ liệu GPS/IMU, camera, LiDAR hoặc object list để lấy quỹ đạo, mô hình đường và những sự kiện như cut-in, phanh, chuyển làn, rẽ. RoadRunner và RoadRunner Scenario tiếp tục hỗ trợ dựng/chỉnh sửa cảnh, thiết lập chuyển động, mô phỏng và xuất dữ liệu theo chuẩn ASAM. MathWorks còn có ví dụ kỹ thuật công khai về cách phát hiện sự kiện từ dữ liệu cảm biến bằng các điều kiện trên chuyển động và khoảng cách.

Đây là **nguồn tham khảo phương pháp thực tế nhất cho detector ban đầu**: nhóm có thể tự xây dựng một phiên bản rule-based theo ý tưởng được công bố, rồi thử trên AV2. Nếu tự lập trình lại, phải ghi rõ đó là phương pháp tham khảo từ MathWorks, không phải kết quả chạy phần mềm MathWorks.

Nguồn: [Scenario Builder](https://www.mathworks.com/products/scenario-builder.html), [Ví dụ phát hiện sự kiện](https://www.mathworks.com/help/driving/ug/extract-key-scenario-events-from-recorded-sensor-data.html).

**TNO – StreetWise**

StreetWise tự động biến dữ liệu giao thông thật thành các hoạt động, nhóm tình huống, tham số và thống kê. Các scenario được lưu vào cơ sở dữ liệu để tìm kiếm, phân tích tần suất xuất hiện, đánh giá độ bao phủ và tạo bài kiểm thử phục vụ đánh giá an toàn. StreetWise vì vậy đi xa hơn bước xuất một file mô phỏng: họ quan tâm liệu tập tình huống có đủ cơ sở để đánh giá hệ thống lái tự động hay không.

Bài học cho nhóm là **số lượng file `.xosc` tạo được không phản ánh đầy đủ giá trị của thư viện scenario**. Về lâu dài còn cần xem các tình huống có trùng lặp không, có đại diện cho nhiều điều kiện giao thông không và các tham số có phù hợp dữ liệu thật không. Tuy nhiên, phân tích độ bao phủ ở quy mô lớn chưa phù hợp mục tiêu bốn tuần.

Nguồn: [TNO StreetWise](https://www.tno.nl/en/digital/smart-traffic-transport/safety-assessment-automated-driving/streetwise/).

### 3.2. Kết luận từ khảo sát

Các sản phẩm trên đã thực hiện được nhiều phần của quy trình `dữ liệu lái xe → phát hiện tình huống → trích xuất tham số → tạo kịch bản → mô phỏng`. Foretellix và TNO còn có các chức năng phân tích KPI, mức độ bao phủ; dSPACE và MathWorks có hệ sinh thái dựng cảnh/mô phỏng hoàn chỉnh. Vì thế, **việc ScenarioMiner tự động xuất `.xosc`, chạy được esmini hoặc có giao diện quản lý chưa đủ để gọi là một đóng góp mới**.

Nhóm cũng chưa có quyền chạy cả bốn sản phẩm trên cùng bộ dữ liệu. Khảo sát này giúp đối chiếu *chức năng đã có*, chứ **không phải benchmark để kết luận ScenarioMiner chính xác hơn đối thủ**. Việc tài liệu công khai không nêu một chức năng hay một con số cũng không chứng minh sản phẩm thiếu chức năng đó.

Với nguồn lực hiện tại, nhóm nên chọn một vấn đề nhỏ để làm kỹ và chứng minh bằng kết quả đo được, thay vì cố tái tạo toàn bộ hệ thống thương mại.

### 3.3. Hướng phát triển đề xuất

| Hướng | Giá trị muốn tạo ra | Ưu tiên |
|---|---|---|
| **Có thể kiểm chứng và tái lập** | Công khai cách chọn dữ liệu, định nghĩa sự kiện, cấu hình detector, cách đánh giá và kết quả. Người khác có thể chạy lại trên cùng dữ liệu công khai. | **Nền tảng MVP** |
| **Truy ngược từng scenario về dữ liệu gốc** | Lưu scene, khoảng thời gian, actor liên quan, tham số, phiên bản thuật toán, file `.xosc` và log esmini để kỹ sư biết kịch bản được tạo ra từ đâu. | **Nền tảng MVP** |
| **Kiểm tra kịch bản chạy đúng, không chỉ chạy được** | So quỹ đạo và thời điểm xảy ra sự kiện trong esmini với dữ liệu gốc. Một file hợp lệ nhưng làm sai diễn biến tình huống phải được phát hiện. | **Ưu tiên nghiên cứu** |
| **Phát hiện tương tác ít phụ thuộc vạch/làn đường** | Dùng chuyển động tương đối, khoảng cách và vùng xung đột giữa các xe; hướng đến cảnh giao thông hỗn hợp, nhiều xe máy. | **Hướng mở rộng khi có dữ liệu và nhãn phù hợp** |
| **Ưu tiên trường hợp cần người kiểm tra** | Đưa tình huống bất thường, thiếu chắc chắn hoặc có nguy cơ cao lên trước trong hàng chờ duyệt; lưu phản hồi để cải thiện hệ thống. | Sau MVP |
| **Thư viện scenario có độ bao phủ** | Loại trùng lặp, theo dõi loại tình huống và khoảng tham số đã có; về sau mới sinh biến thể trong miền hợp lý. | Sau MVP |

Các hướng này **không đồng nghĩa đều là phát minh mới**. Truy vết, đánh giá replay và quản lý coverage đã xuất hiện ở những giải pháp khác. Giá trị trước mắt của ScenarioMiner là làm rõ, công khai và kiểm chứng được chúng trên dữ liệu thực; muốn có đóng góp thuật toán, nhóm cần chỉ ra một hạn chế cụ thể của phương pháp đối chứng rồi thử nghiệm cải tiến.

Một lựa chọn đáng nghiên cứu là **giữ nguyên tương tác quan trọng khi đơn giản hóa quỹ đạo để xuất sang mô phỏng**: kịch bản vẫn phải giữ đúng thời điểm xe cắt vào, khoảng cách gần nhất và diễn biến tương đối giữa các xe, thay vì chỉ cho chạy được. Đây mới là giả thuyết đề xuất, chưa khẳng định phương pháp mới hay hiệu quả hơn khi chưa có thực nghiệm và đối chiếu nghiên cứu trước.

### 3.4. Định hướng áp dụng vào PRD hiện tại

Trong MVP bốn tuần, nhóm bắt đầu với **ba loại sự kiện** Cut-in, Hard Braking và Pedestrian Crossing (nay thêm Oncoming Intrusion và Cut-out); dùng AV2 Motion làm nguồn dữ liệu chính và esmini để chạy kịch bản. Phần bắt buộc là hoàn thiện quy trình từ dữ liệu thật đến `.xosc`, có liên kết về log gốc và có kết quả kiểm tra. Nếu cần nghiên cứu sâu, ưu tiên **một loại sự kiện, trước mắt là Cut-in**, thay vì mở rộng đồng thời nhiều tính năng.

Hướng giao thông hỗn hợp là cơ hội đáng quan tâm vì sát bối cảnh Việt Nam, nhưng chỉ nên đưa thành mục tiêu nghiên cứu chính sau khi xác minh được dataset có quỹ đạo đủ tốt, nhãn phù hợp và cách so sánh đáng tin cậy. Tích hợp Blender hoặc dựng môi trường 3D đẹp hơn có thể làm demo trực quan hơn, **không phải ưu tiên để giải quyết bài toán cốt lõi**.

**Quyết định còn cần nhóm chốt:** sẽ tập trung cải thiện *phát hiện Cut-in* trong trường hợp khó, hay cải thiện *độ khớp khi tái hiện Cut-in* trong simulator. Hai lựa chọn dẫn đến phương pháp và cách đánh giá khác nhau; không nên ghi cả hai là đóng góp đã đạt được. Dù chọn hướng nào, vẫn cần đo chất lượng của toàn bộ quy trình ở mức cơ bản; phần so sánh **baseline với phương pháp cải tiến** chỉ làm sâu ở hướng được chọn (Mục 12.5).

## 4. Phạm vi chức năng

### 4.1. Bắt buộc – P0

- Import subset Argoverse 2 Motion Forecasting hoặc dataset nội bộ được cấp quyền qua đường dẫn cấu hình.
- Chuẩn hóa timestamp, tọa độ, đơn vị, track ID và trajectory.
- Phát hiện Cut-in, Hard Braking, Pedestrian Crossing, Oncoming Intrusion, Cut-out.
- Event extraction và parameter extraction.
- Tạo scenario record có cấu trúc.
- Sinh và kiểm tra OpenSCENARIO `.xosc`.
- Từ scenario nháp, chọn các giá trị đầu vào trong Min/Max để tạo một biến thể riêng; giữ nguyên scenario nguồn, chạy kiểm chứng và hiển thị tiến độ job.
- Chạy thử bằng esmini và lưu trạng thái/log.
- Scenario Library: tag, filter, search và xem chi tiết.
- HITL workflow với Engineer và Reviewer.
- Báo cáo Precision/Recall/F1 dựa trên nhãn tay và quy tắc đối chiếu thống nhất.
- Đo thử độ khớp tái hiện cho một nhóm Cut-in đã chạy được trong esmini.
- Demo đầu-cuối.

### 4.2. Có thể làm nếu còn thời gian

- Hiển thị trajectory 2D và timeline sự kiện.
- Chỉnh sửa tham số trực tiếp trên giao diện.
- Lưu phiên bản scenario và lịch sử review.
- AI Explanation: LLM tạo mô tả dễ hiểu từ dữ liệu đã trích xuất.
- Feedback Learning: thu thập phản hồi reviewer để cải thiện rule/threshold hoặc dữ liệu huấn luyện.

### 4.3. Ngoài phạm vi 4 tuần

- Huấn luyện deep learning model phức tạp.
- Dự đoán trajectory.
- Xây dựng engine mô phỏng 3D riêng.
- Hỗ trợ toàn bộ tính năng của OpenSCENARIO.
- Vector database, AI agent hoặc hệ thống multi-agent.
- Parameter sweep quy mô lớn, HDBSCAN clustering và uncertainty calibration.
- Tự động sinh hàng loạt biến thể; MVP chỉ tạo từng biến thể theo yêu cầu kỹ sư.
- Triển khai production-scale hoặc hệ thống IAM doanh nghiệp.

## 5. Người dùng và nghiệp vụ

### 5.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Scenario Engineer | Xem event, chỉnh sửa tham số/tag, sinh `.xosc`, gửi duyệt |
| Reviewer | Kiểm tra dữ liệu nguồn và scenario; Approve, Reject hoặc Request Changes |

MVP sử dụng tài khoản demo với hai role. Backend phải kiểm tra quyền reviewer; không chỉ ẩn nút trên frontend.

### 5.2. Luồng nghiệp vụ tổng thể

```mermaid
flowchart TD
    A["Public Dataset<br/>Argoverse 2"] --> B["Data Import"]
    B --> C["Preprocessing & Normalization"]
    C --> D["Event Detection"]
    D --> E["Event Extraction"]
    E --> F["Scenario Parameterization"]
    F --> G["OpenSCENARIO Generation"]
    G --> H["Validation & esmini"]
    H --> I["Scenario Engineer Review"]
    I --> J{"Reviewer Decision"}
    J -->|Approve| K["Scenario Library"]
    J -->|Request Changes| I
    J -->|Reject| L["Rejected"]
```

### 5.3. Trạng thái scenario

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Engineer submits
    SUBMITTED --> APPROVED: Reviewer approves
    SUBMITTED --> REJECTED: Reviewer rejects
    SUBMITTED --> CHANGES_REQUESTED: Reviewer requests changes
    CHANGES_REQUESTED --> DRAFT: Engineer edits
    APPROVED --> [*]
    REJECTED --> [*]
```

Mỗi quyết định review cần lưu người thao tác, thời điểm và nhận xét. Reject/Request Changes phải có comment. Chỉ scenario Approved mới thuộc thư viện chính thức.

## 6. Core AI Pipeline

Pipeline được chia thành 10 bước, từ xử lý trajectory đến tạo scenario và tiếp nhận phản hồi.

| Bước | Công nghệ / phương pháp | Vai trò |
|---|---|---|
| 1. Data Processing | NumPy, Pandas | Chuẩn hóa dữ liệu trajectory |
| 2. Feature Engineering | Feature extraction | Tạo đặc trưng chuyển động và tương tác |
| 3. Candidate Mining | Rules, Isolation Forest | Sàng lọc các đoạn bất thường |
| 4. Event Detection | Rule-based, Random Forest, XGBoost | Nhận diện tình huống |
| 5. Event Segmentation | Temporal analysis | Xác định thời điểm bắt đầu/kết thúc |
| 6. Parameter Extraction | Mathematical algorithms | Tính tốc độ, gia tốc, TTC, khoảng cách |
| 7. Event Scoring | Feature scoring | Xếp hạng mức độ đáng chú ý |
| 8. AI Explanation | LLM | Giải thích tình huống bằng ngôn ngữ tự nhiên |
| 9. Scenario Generation | OpenSCENARIO templates | Sinh kịch bản mô phỏng |
| 10. Feedback Learning | Human-in-the-Loop, Active Learning | Thu thập phản hồi để cải thiện model |

### 6.1. Nguyên tắc triển khai pipeline trong 4 tuần

- Ưu tiên NumPy/Pandas và rule-based detection để sớm có kết quả kiểm chứng được.
- Random Forest, XGBoost và Isolation Forest chỉ đưa vào khi có dữ liệu/nhãn và chứng minh được lợi ích; không bắt buộc phải dùng đồng thời.
- Event Scoring dùng các đặc trưng và ngưỡng có thể giải thích.
- LLM chỉ diễn giải dữ liệu đã được trích xuất; không được tự quyết định tham số vật lý hoặc tính hợp lệ của scenario.
- OpenSCENARIO Generator phải dựa trên scenario record và template có kiểm soát.
- Feedback Learning trong MVP tập trung thu thập quyết định/nhận xét của reviewer và lưu dữ liệu phản hồi. Không đặt mục tiêu huấn luyện lại model tự động trong 4 tuần.

### 6.2. Năm loại sự kiện cần phát hiện

Theo detector `av2-rule-detector` 4.4.0. Ego là xe bị ảnh hưởng có thật trong log. Ngưỡng đầy đủ ở `docs/rules.md`.

| Event | Logic hiện tại | Tham số chính |
|---|---|---|
| Cut-in | Xe khác đi từ bên cạnh vào đường đi thực tế phía trước ego (R43, R54) | Ego/target speed, khoảng cách dọc/ngang, lateral displacement, lane-change duration, minimum distance |
| Hard Braking | Xe trước giảm tốc mạnh trong khoảng thời gian ngắn và xe sau (ego) có TTC hoặc THW ≤ 3 s (R54) | Speed before/after, longitudinal acceleration, deceleration duration |
| Pedestrian Crossing | Người đi bộ băng qua đường đi thực tế của ego, ở trên lòng đường; gồm cả ca xe dừng nhường (R60–R62) | Ego/pedestrian speed, initial distance, crossing duration, minimum distance, time to closest approach |
| Oncoming Intrusion | Xe lấn sang làn ngược chiều, đối đầu với ego, TTC ≤ 5 s (R57) | Ego/actor speed, initial gap, lateral intrusion, TTC |
| Cut-out | Xe trước tách khỏi đường đi của ego, làm lộ xe chậm/đứng phía trước, TTC ego–xe đó ≤ 4 s (R58) | Ego/lead/obstacle speed, gap, lane-change time, TTC |

Các ngưỡng detector phải cấu hình được và lưu cùng kết quả. Nếu thiếu lane hoặc ego track, cần nêu rõ phương pháp thay thế và giới hạn.

## 7. Dữ liệu và mô hình scenario

### 7.1. Dataset

Nguồn mặc định: **Argoverse 2 Motion Forecasting**. Form cũng cho phép **Dataset nội bộ (đường dẫn)**; chỉ dùng nguồn được cấp quyền và đã ẩn danh PII. Chỉ xử lý subset phù hợp với phần cứng và thời gian dự án.

Trước khi sử dụng, nhóm phải xác minh:

- Schema và các trường trajectory/actor thực tế.
- Khả năng xác định ego và actor type.
- Số lượng pedestrian track trong subset.
- Dung lượng, thời gian tải và xử lý.
- Điều khoản license từ nguồn chính thức.

Với dataset nội bộ, backend chỉ nhận path dưới `INTERNAL_DATA_ROOT` và kiểm tra quyền đọc. Không lưu/hiển thị absolute path.

Nếu dataset không cung cấp ego theo cách cần thiết, có thể chọn actor làm **ego giả** theo quy tắc nhất quán. Giao diện và báo cáo phải ghi rõ, không gọi đó là ego thực.

### 7.2. Canonical data schema

Các detector chỉ làm việc với schema chuẩn hóa, không phụ thuộc trực tiếp vào format dataset gốc.

```json
{
  "dataset": "argoverse2_motion",
  "scene_id": "scene_0001",
  "sampling_hz": 10,
  "coordinate_frame": "scene_local",
  "actors": [
    {
      "track_id": "actor_01",
      "actor_type": "vehicle",
      "is_ego": false,
      "states": [
        {
          "timestamp": 0.0,
          "x": 1.2,
          "y": 3.4,
          "heading": 0.1,
          "vx": 5.0,
          "vy": 0.2,
          "ax": 0.0,
          "ay": 0.0
        }
      ]
    }
  ]
}
```

Đây là schema nội bộ đề xuất; cần điều chỉnh sau khi kiểm tra dữ liệu thực tế. Không tự suy diễn trường bị thiếu.

### 7.3. Scenario record

Mỗi scenario cần lưu tối thiểu:

- `scenario_id`, `scene_id`, `event_type`, `status`.
- Actor liên quan và khoảng thời gian event.
- Các tham số quan sát được và tham số tính toán.
- Tags và thông tin detector/config version.
- Nguồn dataset, scene, frame/timestep để truy vết.
- Đường dẫn `.xosc`, trạng thái validation/simulation và log.

Phải phân biệt giá trị quan sát từ log, giá trị tính toán, khoảng tham số đề xuất và giá trị kỹ sư chỉnh sửa.

## 8. Kiến trúc hệ thống

### 8.1. Sơ đồ kiến trúc

```mermaid
flowchart TB
    UI["Next.js / React<br/>Dashboard & Review"] --> API["FastAPI<br/>REST API & Auth"]
    API --> DB[("PostgreSQL<br/>JSONB")]
    API --> REDIS[(Redis<br/>Job Queue)]
    REDIS --> WORKER["Worker<br/>Docker service"]
    WORKER --> PIPE["Scenario Pipeline<br/>Python package"]
    PIPE --> LOAD["AV2 Loader<br/>Normalization"]
    LOAD --> DET["Feature Engineering<br/>Candidate Mining<br/>Event Detection"]
    DET --> PARAM["Segmentation &<br/>Parameter Extraction"]
    PARAM --> GEN["OpenSCENARIO<br/>Generator"]
    GEN --> SIM["esmini Runner<br/>Validation"]
    SIM --> STORE["Scenario Files & Logs"]
    STORE --> DB
    PIPE --> DB
```

### 8.2. Công nghệ đề xuất

| Thành phần | Công nghệ | Mục đích |
|---|---|---|
| Backend/API | Python, FastAPI | REST API, orchestration, authentication; enqueue Run jobs |
| Job queue/worker | Redis + Celery | Hàng đợi bất đồng bộ để worker gọi pipeline Python |
| Data processing | NumPy, Pandas | Đọc và xử lý trajectory |
| ML/Detection | Rules, scikit-learn; XGBoost nếu cần | Candidate mining và event detection |
| Database | PostgreSQL + JSONB | Lưu scene, event, scenario, review |
| Frontend | Next.js / React | Dashboard, explorer, review, library |
| Visualization | Plotly hoặc tương đương | Trajectory 2D, timeline |
| Scenario format | ASAM OpenSCENARIO XML | Mô tả kịch bản mô phỏng |
| Simulator | esmini | Kiểm tra và chạy scenario |
| Packaging | Docker Compose | Frontend, Backend, worker, Redis, PostgreSQL và persistent artifact volume |

**Nguyên tắc kiến trúc:** Dataset adapter, detector, scenario generator và simulator runner phải tách module. Scenario record là nguồn dữ liệu chuẩn để sinh `.xosc`. Không bắt buộc LangGraph, vector database hay LLM agent trong MVP.

Backend không chạy pipeline đồng bộ trong request. `POST /runs` tạo Run `queued`, enqueue vào Redis và trả `202`; worker gọi Python pipeline interface, cập nhật tiến độ/kết quả trong PostgreSQL. PostgreSQL là nguồn trạng thái chuẩn; Redis chỉ giữ job. Retry lỗi tạm thời có giới hạn và job phải idempotent theo `run_id`.

## 9. Yêu cầu chức năng chính

| ID | Chức năng | Yêu cầu MVP |
|---|---|---|
| FR-01 | Data Import | Đọc AV2 val/train hoặc dataset nội bộ theo path được cấp quyền; ghi nhận nguồn, scene ID và trạng thái; PII phải được ẩn danh; lỗi một scene không làm hỏng batch |
| FR-02 | Normalization | Chuẩn hóa timestamp, đơn vị, tọa độ, track ID và trajectory |
| FR-03 | Event Detection | Phát hiện năm event type; lưu threshold, actor và thời điểm |
| FR-04 | Event Extraction | Cắt đoạn trước/trong/sau event; giữ liên kết scene/frame nguồn |
| FR-05 | Parameterization | Tạo scenario record; lưu tham số, đơn vị và nguồn gốc |
| FR-06 | XOSC Generation | Sinh `.xosc` theo template riêng cho từng event type |
| FR-07 | Validation & Simulation | Kiểm tra cấu trúc file, tham chiếu; chạy esmini và lưu log/quỹ đạo đầu ra khi có |
| FR-08 | Scenario Library | Tìm kiếm theo ID/scene/mô tả; lọc theo type, tag, review và simulation status |
| FR-09 | HITL Review | Submit, Approve, Reject, Request Changes; lưu lịch sử và comment |
| FR-10 | Evaluation | Tính TP, FP, FN, Precision, Recall, F1 và độ khớp khoảng thời gian theo từng event type; đánh giá độ khớp tái hiện trên tập đã chọn |
| FR-11 | Authentication | Trang đăng nhập/đăng xuất; ba tài khoản bootstrap Admin/Engineer/Reviewer; session server-side; mật khẩu băm; backend kiểm tra quyền; không tự đăng ký công khai |
| FR-12 | Traceability | Truy ngược scenario về event, scene, detector config và generator version |

### 9.1. Kiểm tra OpenSCENARIO và kết quả mô phỏng

Cần lưu **ba kết quả khác nhau**:

1. **File hợp lệ:** XML đọc được, đúng cấu trúc/schema được chọn và các tham chiếu quan trọng có thể sử dụng. Báo cáo riêng lỗi XML, schema và tài nguyên nếu phát sinh.
2. **Chạy thành công:** esmini tải scenario và chạy hết khoảng thời gian dự kiến, không gặp lỗi khiến kịch bản dừng giữa chừng. Lưu phiên bản esmini, exit code và log.
3. **Tái hiện đúng đến mức nào:** Nếu có quỹ đạo đầu ra, so với dữ liệu gốc sau khi thống nhất thời gian, hệ tọa độ và ID của các actor. Kết quả này được báo cáo riêng, không gộp vào tỷ lệ chạy thành công.

Một file chạy được không có nghĩa xe đã di chuyển đúng như log ban đầu. MVP chỉ sử dụng những tính năng OpenSCENARIO mà bản esmini nhóm chọn hỗ trợ ổn định.

### 9.2. API chính

| Method | Endpoint | Mục đích |
|---|---|---|
| POST | `/api/v1/imports` | Import dataset/scene |
| GET | `/api/v1/scenes` | Danh sách scene |
| POST | `/api/v1/detections` | Chạy detection |
| GET | `/api/v1/events` | Danh sách event |
| POST | `/api/v1/scenarios/from-event/{event_id}` | Tạo scenario |
| GET | `/api/v1/scenarios` | Tìm kiếm/lọc scenario |
| PATCH | `/api/v1/scenarios/{id}` | Sửa tham số/tag |
| POST | `/api/v1/scenarios/{id}/generate-xosc` | Sinh `.xosc` |
| POST | `/api/v1/scenarios/{id}/validate` | Validate/chạy esmini |
| POST | `/api/v1/scenarios/{id}/submit` | Gửi duyệt |
| POST | `/api/v1/scenarios/{id}/review` | Review scenario |
| GET | `/api/v1/reports/detection` | Báo cáo metrics |

API dùng JSON, có cấu trúc lỗi thống nhất. Tác vụ dài có thể trả về `job_id` và trạng thái `PENDING/RUNNING/SUCCEEDED/FAILED`.

## 10. Giao diện MVP

| Màn hình | Nội dung chính |
|---|---|
| Dashboard | Số scene, event, scenario theo trạng thái và kết quả simulation |
| Scene Explorer | Chọn scene/batch, xem metadata và chạy detection |
| Detection Results | Danh sách event, loại sự kiện, thời gian, actor và tham số |
| Scenario Detail | Nguồn dữ liệu, tham số, tags, trạng thái `.xosc`, nút Generate/Validate/Submit |
| Review Queue | Danh sách Submitted, xem chi tiết và Approve/Reject/Request Changes |
| Scenario Library | Search, filter, xem scenario Approved và tải `.xosc` |

Trajectory 2D và timeline được ưu tiên nếu không ảnh hưởng tiến độ hoàn thành các chức năng P0.

## 11. Kế hoạch triển khai 4 tuần

### 11.1. Phân công nhóm

Nguyên tắc phân công: ưu tiên năng lực nghiên cứu và xây dựng pipeline xử lý dữ liệu – thuật toán – mô phỏng. Backend và giao diện web chỉ triển khai ở mức tối thiểu để kết nối, kiểm tra và trình bày kết quả; không tách riêng một thành viên làm Frontend toàn thời gian.

| Thành viên | Vai trò chính | Công việc và đầu ra chịu trách nhiệm |
|---|---|---|
| **Người 1 – Data Engineering** | Dữ liệu và tiền xử lý | Khảo sát cấu trúc AV2; xây dựng data loader; làm sạch, chuẩn hóa trajectory; xử lý timestamp, actor, coordinate và map metadata; xây dựng canonical data schema; tạo tập dữ liệu phục vụ phát triển và đánh giá. |
| **Người 2 – Algorithm & AI** | Phát hiện sự kiện và đánh giá mô hình | Thiết kế feature engineering; xây dựng thuật toán phát hiện Cut-in, Hard Braking, Pedestrian Crossing; triển khai rule-based baseline trước, thử nghiệm ML khi dữ liệu cho phép; tuning threshold; xây dựng ground truth cùng nhóm; đánh giá Precision, Recall, F1 và sai số thời điểm; phân tích trường hợp phát hiện nhầm/bỏ sót. |
| **Người 3 – Scenario & Simulation** | Trích xuất scenario và mô phỏng | Xác định event boundary; tính toán tham số vật lý (speed, acceleration, distance, TTC...); thiết kế scenario representation; xây dựng OpenSCENARIO generator/templates; kiểm tra XML; tích hợp và chạy esmini; phân loại lỗi, ghi log, xuất quỹ đạo mô phỏng để so với log gốc và đo sai số tái hiện trên tập thử. |
| **Người 4 – Platform & Integration** | Backend, lưu trữ và giao diện hỗ trợ | Xây dựng FastAPI và PostgreSQL; thiết kế API/schema lưu event và scenario; kết nối pipeline dữ liệu – detection – generator; triển khai giao diện web tối giản để xem event, scenario, trạng thái mô phỏng và duyệt kết quả; đóng gói, chạy thử và hỗ trợ demo. |

**Phân bổ ưu tiên nguồn lực:** khoảng 85–90% tổng effort dành cho data, thuật toán/model, scenario và simulation; khoảng 10–15% dành cho backend, giao diện web và phần trình bày. Đây là tỷ lệ định hướng, không phải giới hạn cứng theo từng cá nhân.

**Công việc phối hợp:**
- Người 1 và Người 2 cùng thống nhất định dạng dữ liệu đầu vào, feature và quy tắc gán nhãn.
- Người 2 và Người 3 thống nhất event schema, event boundary và bộ tham số cần xuất sang OpenSCENARIO.
- Người 3 và Người 4 thống nhất scenario JSON/API contract để lưu kết quả và hiển thị trạng thái mô phỏng.
- Cả nhóm cùng review dữ liệu mẫu, kiểm thử end-to-end và xác nhận chất lượng đầu ra. Người phụ trách mỗi module chịu trách nhiệm chính; các thành viên khác hỗ trợ kiểm thử và review chéo.

**Lưu ý về phạm vi web:** chỉ cần các màn hình phục vụ luồng chính (danh sách event, chi tiết event/scenario, trạng thái simulation và thao tác approve/reject). Không ưu tiên dashboard phức tạp, phân quyền nhiều cấp, visualization 3D hoặc thiết kế UI cầu kỳ nếu các phần đó làm chậm pipeline cốt lõi.

### 11.2. Thứ tự triển khai

Phạm vi được mở theo bốn mốc. Mốc trước phải có kết quả kiểm chứng được rồi mới sang mốc sau, để rủi ro dữ liệu và simulator lộ ra trước khi nhân rộng detector và giao diện.

| Mốc | Kết quả cần có |
|---|---|
| Dữ liệu và PoC | Đọc được scene thật; có một detection; sinh và chạy thử một `.xosc` trên esmini, hoặc ghi nhận blocker cùng phương án thay thế |
| Detection và đánh giá | Ba detector chạy trên subset; có dữ liệu gán nhãn đầy đủ trong các scene đánh giá, Precision/Recall/F1 và kết quả rule-based baseline |
| OpenSCENARIO và Library | Sinh `.xosc` cho cả ba loại sự kiện; tách tỷ lệ file hợp lệ và tỷ lệ chạy esmini; thử ghi quỹ đạo và tính sai số tái hiện trên Cut-in; có Library |
| HITL và bàn giao | Luồng duyệt chạy được và demo đầu-cuối ổn định. Điều kiện nghiệm thu nằm ở mục 16 |

## 12. Benchmark và kiểm thử

Benchmark cần trả lời hai câu hỏi riêng: **có tìm đúng tình huống không?** và **tình huống đưa vào esmini có giữ được diễn biến gốc không?** Bên cạnh đó là kiểm thử chức năng xuất file, duyệt và quản lý scenario. Không dùng số liệu từ demo quảng bá của Foretellix, dSPACE, MathWorks hoặc TNO để khẳng định thuật toán của nhóm tốt hơn vì chưa chạy trên cùng dữ liệu và cách đánh giá.

### 12.1. Dữ liệu và nhãn đánh giá

- Dùng **AV2 Motion** làm nguồn chính. Chốt danh sách `scene_id` cho tập phát triển và tập đánh giá trước khi báo cáo kết quả; không dùng cùng một scene để vừa chỉnh ngưỡng vừa báo cáo kết quả cuối.
- Mục tiêu ban đầu: **ít nhất 50 scene được xem xét và ghi nhãn đầy đủ**, gồm cả scene có và không có sự kiện. Đây là mục tiêu về *scene được rà soát*, không phải bảo đảm có 50 event dương. Báo cáo số scene và số event thật theo từng loại; mở rộng tập nếu một loại có quá ít mẫu.
- Với mỗi event ghi `scene_id`, `event_type`, `actor_id`, `ego_id`, `start_time`, `end_time`, người gán nhãn và nhận xét nếu cần. Nếu một scene không có event thuộc phạm vi nghiên cứu, ghi rõ là không có; không chỉ lưu các dự đoán mà detector đã tìm ra.
- Có thể chọn thêm scene nghi ngờ chứa sự kiện để tiết kiệm công gán nhãn, **nhưng phải gán nhãn toàn bộ scene đã chọn**, bao gồm các event mà detector bỏ sót. Phân biệt tập lấy ngẫu nhiên và tập chọn theo dấu hiệu/candidate; không suy ra tần suất sự kiện ngoài đời từ tập được chủ động chọn.
- Viết hướng dẫn gán nhãn cho Cut-in, Hard Braking và Pedestrian Crossing, gồm các trường hợp loại bỏ hoặc bị cắt bởi đầu/cuối đoạn 11 giây. Nhờ người thứ hai rà soát một phần nhãn và xử lý bất đồng trước khi chốt tập đánh giá.

### 12.2. Đánh giá event detection

Một dự đoán được tính là **TP** khi cùng scene, đúng loại sự kiện, đúng actor liên quan và khoảng thời gian khớp nhãn tay. Mức độ khớp thời gian đo bằng **Temporal IoU** (độ dài phần giao chia độ dài phần hợp của hai khoảng thời gian); mặc định xét đạt khi `tIoU ≥ 0,5`, đồng thời báo cáo thêm kết quả ở ngưỡng 0,3 nếu số mẫu cho phép. Chốt ngưỡng trước khi chạy test.

- **Đối chiếu một-một:** Một event thật chỉ được ghép với tối đa một dự đoán; nếu detector báo trùng nhiều lần thì phần thừa là FP. Dùng cùng quy tắc ghép cho tất cả các phương pháp.
- **Precision = TP / (TP + FP):** trong số event tìm được, có bao nhiêu đúng.
- **Recall = TP / (TP + FN):** trong số event có thật, tìm được bao nhiêu.
- **F1:** cân bằng Precision và Recall, báo cáo riêng cho năm loại sự kiện.
- **Temporal IoU trung bình** và **sai số start/end time (giây)** trên các cặp ghép đúng: cho biết tìm đúng loại nhưng khoanh khoảng thời gian chính xác đến đâu.

Với trường hợp không có event thật hoặc không có dự đoán, ghi rõ mẫu số và trường hợp metric không xác định; không tự gán F1 = 100%. Báo cáo cả số scene và TP/FP/FN, không chỉ phần trăm. Với event bị cắt ở ranh giới scene, đánh dấu riêng và không dùng để kết luận sai số ranh giới thời gian nếu phần sự kiện thật không quan sát được.

**Baseline phát hiện:** một bộ luật dựa trên gia tốc, chuyển động tương đối và khoảng cách, tham khảo cách làm được MathWorks công bố (nhóm tự lập trình trên AV2). Nếu muốn chứng minh cải tiến detector, chạy **baseline và phương pháp mới trên cùng tập test**, giữ nguyên nhãn và cách ghép event; không gọi kết quả tự lập trình là kết quả của phần mềm MathWorks.

### 12.3. Đánh giá sinh file và chạy esmini

Với từng loại sự kiện, ghi số scenario được thử và ba kết quả:

| Chỉ số | Cách tính / kiểm tra |
|---|---|
| Tỷ lệ file hợp lệ | Số `.xosc` vượt qua bước kiểm tra cấu trúc/schema/tham chiếu được áp dụng ÷ tổng file đem kiểm tra |
| Tỷ lệ chạy thành công | Số `.xosc` được esmini chạy đến hết khoảng thời gian dự kiến ÷ tổng file đem chạy |
| Phân loại lỗi | Lỗi dữ liệu/map, XML, tham chiếu, chức năng esmini không hỗ trợ, lỗi khi chạy hoặc lỗi ghi trace |

Cố định phiên bản OpenSCENARIO XML và esmini đã kiểm thử, lưu cấu hình và đường dẫn tài nguyên; không chỉ kiểm tra file có parse được hay không. Không dùng kết quả chạy thành công để kết luận quỹ đạo tái hiện chính xác.

### 12.4. Đánh giá độ khớp khi tái hiện tình huống

Đây là phần **bổ sung quan trọng nhất so với PRD ban đầu**. Trước mắt đánh giá trên một tập Cut-in có thể chạy được trong esmini. Nếu không đủ Cut-in phù hợp, nhóm ghi rõ giới hạn và chọn một loại sự kiện khả thi khác, không tự tạo kết quả bằng dữ liệu giả.

Cách làm: xuất quỹ đạo actor từ esmini, so với trajectory ban đầu theo cùng timestamp, cùng actor và cùng hệ tọa độ (ghi lại phép chuyển đổi tọa độ nếu có). Tính sai số trên khoảng thời gian được dùng để tái hiện, đồng thời chỉ rõ các trường hợp mất trace hoặc không chạy được.

| Chỉ số | Mục đích | Mức ưu tiên |
|---|---|---|
| **Sai số vị trí 2D (RMSE, m)** | Quỹ đạo mô phỏng lệch log gốc bao xa | Chính |
| **Sai số thời điểm Cut-in (s)** | Thời điểm xe đi vào vùng di chuyển của ego có bị lệch không | Chính, nếu định nghĩa được điểm mốc rõ ràng |
| **Sai số khoảng cách gần nhất (m)** | Tương tác giữa hai xe có bị thay đổi đáng kể không | Chính, nếu có dữ liệu khoảng cách nhất quán |
| Sai số vận tốc (RMSE, m/s) | Xe chạy nhanh/chậm khác log bao nhiêu | Bổ sung |

Nếu chỉ có vị trí tâm actor mà không có kích thước xe đáng tin cậy, dùng **khoảng cách giữa các tâm** và ghi rõ đó không phải khoảng hở thật giữa thân xe. Không sử dụng TTC hoặc kết luận về mức nguy hiểm khi chưa xác định được cách tính phù hợp với loại tình huống.

**Điều kiện so sánh:** Cần đánh giá cả các file chạy thất bại; tỷ lệ chạy thành công có mẫu số là *toàn bộ file đã thử*, còn RMSE chỉ tính trên những file có đủ trace để so và phải công bố số lượng này. Nếu dùng cách xuất gần như nguyên vẹn từng điểm quỹ đạo, RMSE thấp chủ yếu chứng minh bộ xuất file hoạt động tốt, **chưa chứng minh phương pháp tham số hóa tốt hơn**.

### 12.5. Đối chứng và hướng cải tiến

Trong bốn tuần, nhóm chỉ cần **một phép so sánh có ý nghĩa**, dựa trên hướng nghiên cứu được chốt ở Mục 3.4:

- **Nếu chọn cải thiện phát hiện Cut-in:** so phương pháp mới với rule-based baseline bằng Precision/Recall/F1 và Temporal IoU trên cùng tập test. Phân tích thêm các trường hợp khó mà baseline bỏ sót hoặc báo nhầm.
- **Nếu chọn cải thiện tái hiện Cut-in:** dùng cùng tập trajectory đầu vào, cùng phiên bản esmini và so hai cách tạo scenario. Ví dụ: lấy mẫu waypoint đều làm baseline, chọn điểm theo các giai đoạn tương tác làm phương pháp cải tiến. So RMSE, sai số thời điểm, khoảng cách gần nhất và số điểm cần lưu ở mức ngân sách điểm tương đương.

Hai ví dụ trên là **phương án nghiên cứu**, chưa phải kết quả hay kết luận có cải tiến. Nếu chưa kịp triển khai phương pháp mới, vẫn phải báo cáo baseline và hạn chế thay vì tuyên bố đóng góp chưa được kiểm chứng.

### 12.6. Kiểm thử nghiệp vụ và báo cáo kết quả

- Unit test bước đưa tham số vào `.xosc`; kiểm tra entity/action/trigger và các trường hợp lỗi.
- Thử đầy đủ luồng `Submit → Request Changes → Edit → Resubmit → Approve/Reject`; kiểm tra tài khoản Engineer không thể gọi API duyệt.
- Báo cáo cuối cần có: danh sách scene đánh giá, nhãn tay, cấu hình detector, số TP/FP/FN theo loại event, tỷ lệ file hợp lệ/chạy được, kết quả độ khớp tái hiện, một số trường hợp lỗi tiêu biểu và script chạy lại phép đo.
- Những chỉ số như HOTA-Temporal, ECE, coverage theo ODD, phân phối biến thể, PET/DRAC và throughput chưa đưa thành yêu cầu bắt buộc. Chúng phục vụ các bài toán khác hoặc cần tập dữ liệu lớn hơn/phạm vi triển khai rộng hơn.

## 13. Rủi ro và phương án giảm thiểu

| Rủi ro | Mức độ | Phương án |
|---|---|---|
| Không có ego track phù hợp | Cao | Kiểm tra sớm trên subset; dùng ego giả có quy tắc và công bố rõ |
| Thiếu pedestrian track | Cao | Kiểm tra phân bố actor; chọn subset phù hợp; báo cáo giới hạn nếu thiếu |
| Map không tương thích esmini | Cao | PoC sớm; dùng road/network tối giản nếu cần |
| Dataset tải/xử lý quá lớn | Trung bình | Chỉ dùng subset nhỏ, cache và tránh load toàn bộ |
| Detector nhiều false positive | Cao | Ưu tiên rule dễ giải thích; hiệu chỉnh threshold bằng nhãn tay |
| Không đủ nhãn tay hoặc bỏ sót FN khi gán nhãn | Trung bình | Rà soát đầy đủ các scene được chọn, gồm scene không có sự kiện; nhờ người thứ hai kiểm tra một phần |
| `.xosc` không chạy được hoặc quỹ đạo tái hiện lệch lớn | Cao | PoC sớm; giới hạn tính năng esmini; ghi trace và so quỹ đạo với log gốc |
| AI sinh code lỗi hoặc khó bảo trì | Trung bình | Contract-first, PR nhỏ, test và review bắt buộc |
| Scope creep | Cao | Khóa phạm vi P0; tính năng mới phải thay thế task tương đương |
| LLM đề xuất tham số phi thực tế | Trung bình | Không dùng LLM làm nguồn xác thực; validator và reviewer quyết định |

## 14. Quy tắc phát triển và Vibe Coding

- Dùng Git repository chung; `main` luôn ở trạng thái chạy được.
- Mỗi task làm trên branch riêng, pull request nhỏ và tập trung.
- Thống nhất schema/API contract trước khi phát triển song song.
- Code do AI sinh phải được người phụ trách đọc, chạy test và review.
- Không đưa secret, token hoặc dữ liệu không được phép vào prompt.
- Mock data chỉ phục vụ phát triển UI, phải đánh dấu rõ và không dùng làm bằng chứng kết quả thật.

**Definition of Done:** Task đáp ứng acceptance criteria, có test/kiểm tra tái lập, xử lý lỗi cơ bản, không phá contract và được ít nhất một thành viên khác review.

## 15. Demo và bàn giao

### 15.1. Kịch bản demo (5–8 phút)

1. Giới thiệu vấn đề và mục tiêu ScenarioMiner.
2. Chọn subset/scene Argoverse 2.
3. Chạy detection và hiển thị năm loại event.
4. Mở event, xem actor, trajectory, thời gian và tham số.
5. Sinh `.xosc`, hiển thị kết quả validation.
6. Chạy scenario bằng esmini.
7. Engineer gửi duyệt; Reviewer yêu cầu chỉnh sửa hoặc approve.
8. Tìm scenario trong Library và xem báo cáo phát hiện sự kiện, tỷ lệ chạy esmini; minh họa một ví dụ so quỹ đạo mô phỏng với log gốc.

Nên chuẩn bị sẵn scene và kết quả để demo ổn định, nhưng phải phân biệt rõ dữ liệu/kết quả chuẩn bị trước với thao tác chạy trực tiếp.

### 15.2. Deliverables

**Sản phẩm**
- Source code frontend, backend và pipeline.
- Canonical schema và scenario schema.
- Ba detector và bộ event extraction.
- OpenSCENARIO templates/generator và esmini integration.
- Database, Scenario Library và HITL workflow.
- Ground truth, evaluation scripts và bộ dữ liệu demo phù hợp license.

**Tài liệu và bằng chứng**
- Architecture/design document và README.
- Hướng dẫn setup, import dataset và chạy demo.
- Data dictionary và API documentation.
- Báo cáo Precision/Recall/F1 và temporal IoU theo lớp, kèm số TP/FP/FN và danh sách scene đánh giá.
- File `.xosc`, log esmini, trace và báo cáo sai số tái hiện trên tập thử.
- Bằng chứng luồng review và video/demo trực tiếp.
- Danh sách nguồn dữ liệu, thư viện và license.

## 16. Definition of MVP Complete

MVP được nghiệm thu khi hoàn thành các điều kiện sau:

- [ ] Import được AV2 hoặc dataset nội bộ được cấp quyền; path được giới hạn và dữ liệu đã ẩn danh PII.
- [ ] Phát hiện được Cut-in, Hard Braking và Pedestrian Crossing trên dữ liệu phù hợp.
- [ ] Có event extraction, parameterization và source traceability.
- [ ] Sinh được `.xosc` cho cả năm event type.
- [ ] Có XML validation và kết quả chạy thử esmini.
- [ ] Có Scenario Library với search/filter/tag.
- [ ] Có Engineer/Reviewer và đầy đủ luồng HITL.
- [ ] Có tập scene được rà soát và báo cáo Precision/Recall/F1 theo lớp, kèm quy tắc ghép event, ngưỡng thời gian và số TP/FP/FN.
- [ ] Có báo cáo riêng tỷ lệ `.xosc` hợp lệ và tỷ lệ chạy esmini thành công, kèm số lượng mẫu.
- [ ] Có thử nghiệm so quỹ đạo từ esmini với log gốc trên một nhóm scenario phù hợp, hoặc báo cáo rõ lỗi kỹ thuật ngăn việc đo; không tuyên bố đã tái hiện chính xác khi chưa đo.
- [ ] Có README, hướng dẫn setup và demo end-to-end.
- [ ] Công bố rõ giới hạn về ego giả, map fallback, dataset bias và simulator compatibility.

## 17. Quyết định cần chốt

Các quyết định sau khóa schema, dữ liệu demo và khả năng chạy esmini. Cần chốt trước khi các module phát triển song song.

1. Nguồn tải Argoverse 2 chính thức và license.
2. Cách xác định ego/ego giả và actor type.
3. Coordinate frame, đơn vị và canonical schema.
4. Danh sách scene tập phát triển/tập đánh giá, cách chọn scene có và không có event.
5. Định nghĩa năm event type, annotation guideline và ngưỡng tIoU/matching.
6. PoC sinh `.xosc`, chạy esmini và thu được trajectory đầu ra.
7. Scenario JSON/API contract giữa bốn thành viên.
8. Môi trường chạy chính và khả năng xử lý dữ liệu.
9. Hướng nghiên cứu chính: cải thiện phát hiện hay độ khớp khi tái hiện; từ đó chốt baseline đối chứng.

---

## Phụ lục: Nguyên tắc cốt lõi

Giá trị của ScenarioMiner không chỉ nằm ở việc phát hiện event, mà ở khả năng tạo ra một chuỗi kết quả **có thể truy vết và kiểm chứng**:

```mermaid
flowchart LR
    A["Source Data"] --> B["Detected Event<br/>with Evidence"]
    B --> C["Parameterized<br/>Scenario"]
    C --> D["OpenSCENARIO<br/>File"]
    D --> E["Simulator<br/>Validation"]
    E --> F["Human Review<br/>& Approval"]
    F --> G["Reusable<br/>Scenario Library"]
```

Không dùng dữ liệu mock để tuyên bố detector đã chạy trên dữ liệu thật; không dùng XML parse thành công để tuyên bố scenario đã chạy thành công; không dùng esmini chạy thành công để tuyên bố scenario đã tái hiện đúng; không dùng kết quả dựa trên ego giả để khẳng định đã tái hiện chính xác hành vi của xe ego thực.
