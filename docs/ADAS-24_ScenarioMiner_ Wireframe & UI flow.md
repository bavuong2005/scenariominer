# ScenarioMiner — UI contract

Tải ZIP hiển thị thông báo API nếu log nguồn không hợp lệ hoặc vượt giới hạn số mục.

Tài liệu này mô tả hành vi của HTML wireframe trong cùng thư mục. **HTML là chuẩn cho nhãn, thành phần, trạng thái nhìn thấy và đường đi của người dùng.** Tài liệu này ghi lại contract để code; khi khác nhau, sửa tài liệu theo HTML hoặc cập nhật HTML khi người dùng yêu cầu đổi thiết kế.

## Phạm vi của wireframe

- Năm tab: **Nạp log**, **Kịch bản** (hai chế độ **Gốc** và **Biến thể**), **Hàng duyệt**, **Thư viện**, **Báo cáo**. Mỗi vai trò chỉ thấy tab của mình (xem mục Vai trò). File HTML wireframe chưa cập nhật theo cấu trúc này; với điều hướng, tài liệu này là chuẩn.
- Nguồn dữ liệu gồm Argoverse 2 val, Argoverse 2 train và **Dataset nội bộ (đường dẫn)**.
- Form có năm loại tình huống: Cut-in, Phanh gấp, Người đi bộ băng ngang, Xe ngược chiều lấn làn (R57), Cut-out (R58).
- Run thật kiểm chứng **esmini**, rồi chạy **CARLA Town05 preflight** trước khi lưu kết quả; admission không tạo video. Mock không kiểm Town05.
- Các số liệu, dữ liệu sự kiện, trạng thái và file tải trong HTML hiện là dữ liệu demo. Backend thay chúng bằng kết quả thật.

Dataset nội bộ được phép dùng. Đường dẫn do UI nhập phải được backend kiểm tra quyền truy cập và giới hạn trong thư mục nguồn được cấu hình. Dữ liệu phải được phép sử dụng và đã ẩn danh PII trước khi pipeline đọc. HTML không có checkbox xác nhận riêng; đây là kiểm soát của lớp nhập dữ liệu và vận hành.

## Vai trò

Khi chưa có phiên hợp lệ, web mở trang đăng nhập gồm tên đăng nhập, mật khẩu, nút **Đăng nhập** và thông báo lỗi chung. Không có đăng ký công khai. Sau đăng nhập, header hiển thị tên, vai trò và nút **Đăng xuất**; không có dropdown tự đổi role. Phiên dùng cookie HttpOnly; nếu hết hạn, web quay về trang đăng nhập.

| Role | Hành động |
|---|---|
| Admin | Làm mọi thao tác engineer và reviewer; vẫn tuân thủ điều kiện trạng thái của từng thao tác |
| Engineer | Tạo Run, xem/sửa khoảng tham số, tạo biến thể, chạy thử scenario, gửi duyệt, tìm kiếm và tải scenario đủ điều kiện |
| Reviewer | Xem hàng duyệt, chạy/xem mô phỏng, chấp nhận, yêu cầu sửa hoặc từ chối; không sửa tham số, tạo Run/biến thể hay gửi duyệt |

Tab theo vai trò (R53). Sau đăng nhập, web mở thẳng màn chính của vai trò:

| Role | Tab nhìn thấy | Màn mở đầu |
|---|---|---|
| Engineer | Nạp log, Kịch bản, Hàng duyệt, Thư viện | Nạp log (lần chạy gần nhất được chọn sẵn) |
| Reviewer | Hàng duyệt, Thư viện | Hàng duyệt (kịch bản chờ duyệt đầu tiên được chọn sẵn) |
| Admin | Nạp log, Kịch bản, Hàng duyệt, Thư viện, Báo cáo | Báo cáo |

Engineer giữ Hàng duyệt vì đó là nơi yêu cầu video CARLA (R50) và theo dõi kịch bản đã gửi. Ẩn tab chỉ để gọn giao diện, không phải ranh giới quyền.

Backend luôn kiểm tra quyền; UI chỉ phản ánh quyền theo tài khoản trong phiên và `can_decide` từ API. Ba tài khoản bootstrap `admin`, `engineer`, `reviewer` nhận mật khẩu cấu hình riêng từ môi trường triển khai. Không dựa vào việc ẩn nút làm ranh giới bảo mật.

## Trang giới thiệu, ca mẫu và tour (R64)

Chưa đăng nhập, `/` là trang giới thiệu:

```
┌ ScenarioMiner ───────────────────────────── [Xem ca mẫu] [Đăng nhập] ┐
│ Từ log lái xe tới kịch bản mô phỏng đã duyệt                         │
│ 1 Nạp log → 2 Phát hiện → 3 Sinh .xosc + esmini → 4 Người duyệt      │
│ Thuật ngữ: Ego · TTC · OpenSCENARIO/OpenDRIVE · esmini · CARLA       │
│ Form đăng nhập                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

**Xem ca mẫu** mở một kịch bản cut-in thật ở chế độ chỉ đọc (dữ liệu tĩnh, không gọi API): khung so sánh log ↔ esmini (R56), bảng tham số Log / Min / Max, nhãn "Ca mẫu, chỉ đọc", nút quay lại trang giới thiệu. Lần đầu đăng nhập, tour vài bước theo vai trò giới thiệu từng tab; nút **?** trên thanh trên cùng mở lại tour.

Tab và kịch bản đang mở nằm trên URL (`?tab=…&scn=…`, R63) để tải lại hoặc gửi link mở đúng chỗ. Thời gian luôn ghi mốc: "trong log" (theo log gốc) hay "trong kịch bản" (t = 0 của `.xosc`); thanh thời gian tô vùng sự kiện.

Điện thoại (R65):

```
┌ [S] Kịch bản ─────────── [☰ Menu] ┐      ngăn kéo bên phải
│ nội dung tab, bảng thành thẻ dọc  │  →   Nạp log / Kịch bản / Hàng duyệt / Thư viện / Báo cáo
└───────────────────────────────────┘      Trạng thái hệ thống · Tài khoản · ? · Sáng/Tối · Đăng xuất
```

## Luồng tổng quát

```mermaid
flowchart LR
  A[Nạp log] --> B[Chạy pipeline]
  B --> C[Kịch bản · Gốc]
  C -->|Sinh biến thể| K[Kịch bản · Biến thể]
  K -->|Chạy thử esmini đạt| D
  C -->|Chạy thử esmini đạt| D[Gửi duyệt]
  D --> E[Hàng duyệt]
  E -->|Chấp nhận| F[Thư viện]
  E -->|Yêu cầu sửa / Từ chối| G[Trả lời kỹ sư]
  F --> H[Tải .xosc / .xodr]
  C -->|Sửa khoảng| I[Chạy lại esmini]
  I --> C
```

## Nạp log

Form gồm:

- **Nguồn dữ liệu:** Argoverse 2 Motion Forecasting — split val; split train; Dataset nội bộ (đường dẫn).
- **Thư mục chứa scenario:** đường dẫn đầu vào. Bắt buộc với dataset nội bộ; backend chấp nhận path tương đối dưới root cấu hình hoặc path tuyệt đối nếu sau khi resolve (kể cả symlink) nó vẫn nằm bên trong root và khớp nguồn đã đăng ký/quyền truy cập. Với AV2, để trống dùng split cấu hình sẵn; path nhập thêm phải nằm trong AV2 root.
- **Số scenario tối đa:** mặc định 50, không có trần cứng; đây là số scene/log đọc, không phải số event phát hiện.
- **Tên lần chạy.**
- **Loại tình huống:** năm checkbox Cut-in, Phanh gấp, Người đi bộ băng ngang, Xe ngược chiều lấn làn, Cut-out; cả năm bật sẵn. Phải còn ít nhất một loại.
- Hai loại mới (R59): khối sinh lô biến thể và trợ lý tham số ẩn với kịch bản Xe ngược chiều lấn làn/Cut-out, thay bằng một dòng "Loại tình huống này chưa hỗ trợ sinh lô; tạo từng biến thể bằng cột Giá trị tạo.". Ở Hàng duyệt, lựa chọn CARLA của Xe ngược chiều lấn làn bị vô hiệu với chú thích "Chưa có bản CARLA cho loại này". Phát lại 2D của Cut-out vẽ thêm xe đứng/chậm (Obstacle).

Nút chính **Chạy pipeline** tạo một Run. Nút **Đặt lại** đưa trạng thái form/progress về ban đầu. Phía dưới là lịch sử các lần chạy.

Progress có năm bước: đọc và chuẩn hóa log; tiền xử lý quỹ đạo; phát hiện sự kiện; trích tham số; sinh `.xosc`, chạy esmini và Town05 preflight. Bước cuối hiện số ứng viên đã preflight/tổng, số bị loại và lý do. Run thật hoàn tất sau khi các ứng viên được preflight; scenario đạt chưa có video. Preflight không xác nhận camera, encoder, frame coverage hay đồng bộ ba góc. Engineer/reviewer chủ động yêu cầu CARLA ở Hàng duyệt để ghi ba góc; mở màn hình không tự enqueue. Run dài chạy bất đồng bộ và UI nhận tiến độ/trạng thái từ API; mock không có kiểm chứng Town05.

Khi runner báo không spawn đủ actor, Preflight dừng và dọn lượt lỗi rồi tiếp tục ứng viên kế tiếp; UI cập nhật số đã kiểm tra/số bị loại và lý do khởi tạo hiện có. Không thêm thao tác UI. Timeout thật, lỗi dịch vụ hoặc cleanup chưa xác nhận vẫn hiển thị Run thất bại.

RPC đọc trước runner lỗi tạm thời được worker thử tối đa 3 lần; UI tiếp tục hiển thị Run đang chạy với số ứng viên đã kiểm tra thực tế, không chuyển failed ngay sau lần timeout đầu. Hết lượt vẫn hiện lỗi kết nối worker tới CARLA; không hướng người dùng ở máy từ xa bật CARLA trên máy trình duyệt. Không thêm thao tác UI.

Tiến độ Run thật ghi bộ phát hiện đã dùng cạnh trạng thái: **Luật nới lỏng + ML** hoặc **Luật 4.4.0** (R1a). Form không có lựa chọn này.

## Sự kiện

Workspace ưu tiên Run đang chọn, danh sách event và replay của event thật. Phần **Ca mẫu CARLA** nằm trong mục thu gọn mặc định; khi mở, từng video ghi sẵn vẫn có nhãn **Video demo quay sẵn** và ca nguồn, không được nhầm với job mô phỏng mới ở Hàng duyệt.

Cột trái có lọc theo năm loại và tìm theo mã scenario. Mỗi dòng có loại, mã event, mã scenario, thời gian, điểm detector và trạng thái.

Chi tiết của kịch bản gốc c2 (R56) có khung so sánh hai panel, dùng chung thanh thời gian và khung nhìn (xoay theo hướng Ego log lúc t = 0, tâm bám Ego log):

```
┌ Log gốc (AV2) ────────────────┬ esmini (.xosc + .xodr) ───────────┐
│ làn + vạch qua đường AV2      │ làn đọc từ .xodr                  │
│ Ego · Actor · xe nền ·        │ Ego · Actor · Bg* · BgPed*        │
│ người đi bộ nền · đối tượng   │ (vệt mờ: vị trí log để so sánh)   │
│ khác (mờ)                     │                                   │
├───────────────────────────────┴───────────────────────────────────┤
│ ▶ ───────●──────────────────── 2,4 / 6,0 s   1×                   │
│ [Lệch nhất 3,8 s] [Gần nhất trong log 6,1 s] [Gần nhất trong esmini]│
│ Khoảng cách Ego – actor: log (nét đứt), esmini, vùng chênh lệch     │
│ Gần nhất log/esmini · Lệch lớn nhất · RMSE lệch · Lệch lúc này      │
│ Ego 11,2 m/s · Actor 9,8 m/s · xe nền                              │
└────────────────────────────────────────────────────────────────────┘
```

Mỗi panel có chip "cách nhau X m" (khoảng cách tâm Ego – actor lúc t). Nút mốc và biểu đồ khoảng cách (bấm để tua) tính trên trình duyệt từ `/log` và quỹ đạo esmini mỗi 0,1 s, không thêm API. Khung hẹp (cột danh sách chiếm chỗ, mobile) xếp hai panel chồng lên nhau. Phát lại 2D ở Hàng duyệt dùng cùng kiểu panel, một panel esmini.

Scenario không có log (Run cũ, đường thẳng) chỉ có panel esmini như trước. Phát lại 2D vẽ làn từ `.xodr`; không đọc được thì vẽ đường thẳng mẫu.

Chi tiết hiển thị quỹ đạo nhìn từ trên, trạng thái scenario, bảng tham số (giá trị trích được không sửa; Min/Max có thể sửa) và kiểm tra esmini. Khi kỹ sư bấm **Chạy thử trong esmini**, kết quả mới nhất hiển thị trạng thái hợp lệ/không hợp lệ và RMSE dọc/ngang. Chỉ khi XML hợp lệ, mô phỏng đạt và tham số chưa đổi sau lần chạy đó mới bật **Gửi duyệt**.

Sửa Min/Max làm kết quả mô phỏng cũ thành stale; phải chạy lại scenario được chọn. Không chạy lại toàn bộ Run.

Ngay dưới bảng tham số có cột **Giá trị tạo** cho tham số đầu vào mà generator hỗ trợ; chỉ số đầu ra như min distance/TTC được ghi **Tính sau chạy**. Giá trị tạo mặc định bằng giá trị log và phải nằm trong Min/Max đã lưu. Engineer bấm **Tạo kịch bản mới và kiểm chứng** để enqueue một job; nút có spinner/trạng thái trong khi worker áp giá trị vào logical data, sinh `.xosc` mới và chạy esmini. Khi xong, UI mở scenario mới dạng draft, hiển thị mã `-VNN`, nguồn gốc, giá trị đã chọn, trạng thái XML/mô phỏng và replay. Scenario nguồn cùng artifacts của nó không đổi. Run mock không có dữ liệu logic để sinh biến thể.

Bảng tham số dùng thanh trượt (R52): mỗi dòng có thanh hai đầu cho Min/Max trong khoảng V1 cho phép, dấu mốc giá trị log, và thanh một đầu cho Giá trị tạo trong Min/Max. Ô số cạnh thanh vẫn nhập được giá trị chính xác. Khoảng chưa lưu vẫn hiện trạng thái **Chưa lưu thay đổi**.

Dưới bảng là khung **Sinh kịch bản mới** có hai chế độ:

```
┌ Sinh kịch bản mới ───────────────── [ Cơ bản | Nâng cao ] ┐
│ Cơ bản:  Số gợi ý [10]  (Gợi ý kịch bản)                   │
│ Nâng cao: [ô yêu cầu cho trợ lý AI ……………] (Hỏi trợ lý)      │
│           ràng buộc AI đề xuất · xem trước · (Gợi ý theo đề xuất)│
│ ─────────────────────────────────────────────────────────── │
│ ☑ Tất cả  ·  Va chạm 3 · Rất nguy hiểm 3 · Nguy hiểm 2 · An toàn 2 │
│ ☑ Va chạm       TTC 0,0 s   khoảng hở 8,2 m · v ego 11,4 m/s │
│ ☑ Rất nguy hiểm TTC 1,1 s   …                    ngoài Min/Max │
│ ☐ An toàn       TTC 4,6 s   …                                 │
│                         (Bỏ gợi ý)  (Sinh 9 kịch bản)        │
└────────────────────────────────────────────────────────────┘
```

Gợi ý chỉ là danh sách xem trước, chưa tạo gì. Engineer tick một hoặc nhiều dòng rồi bấm **Sinh N kịch bản**; backend kiểm lại và báo bộ bị loại. Mỗi dòng ghi mức dự đoán bằng chữ và màu, giá trị các tham số đầu vào, và nhãn **ngoài Min/Max** khi bộ lấy từ miền nới. Chế độ Nâng cao gửi yêu cầu cho trợ lý (R47), hiện lời giải thích, ràng buộc và xem trước; nút **Gợi ý theo đề xuất** cho ra danh sách tick như chế độ Cơ bản. Máy chủ chưa cấu hình khóa Claude API thì Nâng cao báo rõ và Cơ bản vẫn dùng được.

## Kịch bản: chế độ Biến thể

Tab **Kịch bản** gộp hai danh sách cũ (Sự kiện và Kịch bản sinh). Đầu danh sách có nút chuyển **Gốc N / Biến thể M**: Gốc là scenario lấy từ log (mặc định), Biến thể là scenario có `parent_scenario_id` khác null của Run đang chọn. Hai danh sách không trộn lẫn; mỗi chế độ giữ bộ lọc và lựa chọn riêng. Bố cục chung: chọn Run, danh sách bên trái, chi tiết bên phải.

- Danh sách gom theo kịch bản gốc (tiêu đề nhóm là mã scenario gốc và loại tình huống). Mỗi dòng có mã `-VNN`, trạng thái duyệt và mức xung đột esmini (Va chạm / Rất nguy hiểm / Nguy hiểm / An toàn). Lọc theo loại, trạng thái và tìm theo mã như tab Sự kiện; ô **Kịch bản gốc** lọc theo một nguồn.
- Đầu chế độ ghi rõ biến thể chạy trên đường thẳng minh họa, chưa trên bản đồ AV2 (R55); không có panel log (R56).
- Chi tiết có replay 2D, kiểm chứng XML/esmini, mức xung đột, cảnh báo vật lý, bảng tham số với **Giá trị đã sinh** chỉ đọc thay cho thanh Giá trị tạo, và nút **Mở kịch bản gốc** chuyển sang chế độ Gốc. Engineer vẫn sửa Min/Max, **Kiểm chứng bằng esmini** và **Gửi duyệt** như scenario gốc.
- Khung **Sinh kịch bản mới** chỉ có ở chế độ Gốc. Sau khi sinh, nút **Mở** của từng dòng tiến độ chuyển sang chế độ Biến thể và chọn đúng scenario mới.
- Run chưa có scenario sinh thì hiện trạng thái trống hướng về chế độ Gốc.

## Hàng duyệt

Workspace chia thành danh sách chờ duyệt, viewer bằng chứng và panel quyết định. Trên màn rộng, ba vùng cùng nằm trong khung; tại tablet và mobile, chúng xếp theo thứ tự danh sách → viewer → quyết định. Engineer và reviewer chọn **2D**, **esmini** hoặc **CARLA** ở chi tiết scenario. 2D phát quỹ đạo đã lưu. esmini mở cửa sổ trên máy người dùng với preset camera chase/driver/top đã chọn trước; điều khiển camera native của esmini vẫn hoạt động. Lựa chọn CARLA ghi **đường thẳng minh họa** (R56): bản CARLA dựng lại đường thẳng, không phải bản đồ AV2. CARLA chỉ chạy khi người dùng yêu cầu, chạy kịch bản một lần trên Town05 và ghi đồng bộ video chase, driver, top trong cùng job; preflight của Run không tạo media và không thay thế lần render này. Nút Trình chiếu phát đồng thời các video có sẵn với một thanh tua. Nút phóng to yêu cầu fullscreen trình duyệt ngay và mở trình phát phủ toàn màn hình; nếu trình duyệt chặn thì dùng khung xem dự phòng phủ viewport và hướng dẫn mở app trong tab riêng. Tab đổi góc giữ thời điểm phát, hai bảng dọc chú thích phím tắt: **Space** phát/tạm dừng, **←/→** tua lùi/tiến 1 giây, **K** chuyển góc khả dụng tiếp theo. Phím tắt chỉ hoạt động khi khung xem lớn đang mở; video không có âm thanh hoặc phụ đề. Job cũ có một video vẫn xem được dưới góc chase.

Danh sách các scenario đã gửi, kèm người gửi và thời gian. Chi tiết gồm log gốc, kịch bản tái hiện trong esmini, tham số chỉ đọc, trạng thái kiểm chứng và ô lý do/ghi chú.

- **Chấp nhận:** không bắt buộc comment.
- **Yêu cầu sửa** hoặc **Từ chối:** comment bắt buộc.
- Reviewer quyết định cả scenario logic và khoảng tham số đang được đề xuất.
- Mỗi quyết định được ghi vào lịch sử review; chỉ scenario được duyệt và mô phỏng đạt mới được tải vào bộ kiểm thử chính thức.

Sửa lỗi cleanup/khóa CARLA không thêm thao tác hay trạng thái UI: lỗi camera vẫn hiện tại job, không công bố video dở; endpoint chưa xác nhận dọn sạch vẫn cần recovery. Admission nhường yêu cầu review tại ranh giới scenario và kiểm tra lại trạng thái khi lấy lại khóa.

## Thư viện

Bộ lọc gồm loại tình huống (năm loại), trạng thái duyệt (Đã duyệt/Chờ duyệt/Bản nháp), tag và tìm theo scenario ID/loại. Có thể xem các trạng thái theo bộ lọc; chỉ bản **Đã duyệt** và `sim_status = passed` được tải vào bộ kiểm thử chính thức.

Bảng có scenario ID, loại, tag, trạng thái duyệt, kết quả esmini và liên kết `.xosc`/`.xodr`. `.xodr` chỉ có khi scenario có đường xuất riêng. Tệp demo hiện trong HTML không phải file chạy thật.

## Báo cáo

Người dùng chọn một Run. Màn hình có Precision/Recall theo loại, tỷ lệ xuất hợp lệ, RMSE dọc/ngang, phân bố scenario và thời gian xử lý theo số log. Số liệu trong HTML là minh họa; API phải trả số liệu của Run/dữ liệu benchmark thật.

Nếu Run chưa có nhãn tay hoặc chưa cấu hình ngưỡng overlap, API trả `metrics: null` và UI không hiện Precision/Recall. Ghi chú thuộc về Run đang chọn. Nút CSV xuất đúng bảng đang hiển thị.

## Phân biệt MVP và phần mở rộng

Form Nạp log dùng năm loại tình huống; Run thật chạy esmini rồi kiểm chứng render CARLA Town05 (R50). CARLA cũng là lựa chọn chạy lại trong Hàng duyệt. Xe đi ngược chiều, parameter sweep quy mô lớn, clustering/dedup, mô tả LLM và hiệu chuẩn uncertainty cần cập nhật phạm vi và wireframe trước khi triển khai.


Khi t?i k?ch b?n (.zip), g?i g?m esmini, CARLA v? th? m?c log ngu?n gi? nguy?n t?n. N?u log ngu?n kh?ng kh? d?ng, hi?n th? l?i t?i t? API.


N?p log c? toggle Ki?m ch?ng Preflight, m?c ??nh t?t. B?t s? ki?m ch?ng Town05 tr??c khi l?u; t?t b? b??c n?y v? cho ph?p fallback OpenDRIVE khi xem CARLA.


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