# ScenarioMiner | Thiết kế lại workspace phân tích và duyệt kịch bản

Bản bàn giao cho GPT-6 Luna Max. Phạm vi ưu tiên là Hàng duyệt và Sự kiện. Kế hoạch camera và hợp đồng simulator hiện hành vẫn là tài liệu tham chiếu.

## 1. Vì sao lần trước chưa ra chất ScenarioMiner

UI/UX Pro Max giúp chọn font, mật độ và quy tắc tương phản. Lần triển khai trước dùng các gợi ý đó chủ yếu cho CSS và toolbar, trong khi thứ tự nội dung và cách thao tác trên hai màn chính thay đổi ít. Kết quả review lần trước dựa trên mã nguồn. Build thành công và đo tương phản màu chưa cho biết người dùng sẽ nhìn vào đâu trước trong giao diện thực tế.

| Hiện trạng trong repo | Ảnh hưởng tới người dùng | Thay đổi đề xuất |
| --- | --- | --- |
| `page.tsx` đặt `CarlaDemo` phía trên danh sách Sự kiện. | Video mẫu chiếm phần đầu màn hình trước cả Run và sự kiện đang phân tích. | Đưa demo xuống mục thu gọn “Ca mẫu CARLA”. Đặt Run, danh sách và replay của ca được chọn lên đầu. |
| Hàng duyệt xếp simulator, tải ZIP, tham số, ghi chú và quyết định thành một cột dài. | Reviewer phải cuộn qua bằng chứng để tới quyết định. | Đặt player ở giữa, tham số và thao tác duyệt ở cột bên phải trên màn rộng. |
| Các màn dùng cùng kiểu card, phần giới thiệu chung và nhiều trạng thái lặp. | Thứ tự ưu tiên giữa ca đang chọn, bằng chứng và thông tin phụ chưa rõ. | Dùng một header gọn cho từng màn, đường phân cách giữa vùng làm việc và màu nhấn dành cho lựa chọn/trạng thái có ý nghĩa. |
| `page.tsx` dùng chung `selected` và `query` giữa nhiều màn, đồng thời refresh định kỳ. | Dễ giữ lựa chọn hoặc bộ lọc từ màn khác. Giá trị Min/Max đang sửa nằm trong danh sách mà lần refresh có thể ghi đè. | Tách state theo màn, lưu bản nháp tham số theo scenario ID, giữ lựa chọn khi bản ghi vẫn thuộc danh sách hiện tại. |

Các nhận định trên dựa vào source hiện tại và báo cáo lần trước. Agent triển khai cần chụp giao diện thật trước khi sửa để đối chiếu.

## 2. Hướng giao diện đề xuất

**Một bàn phân tích kịch bản ADAS.** Ngay khi mở Hàng duyệt, người dùng đọc được ba thứ theo thứ tự: ca đang duyệt, diễn biến của ca, hành động tiếp theo. Bản sắc đến từ quỹ đạo, vạch làn, ego/actor, dấu thời gian, mốc nguồn dữ liệu và trạng thái kiểm chứng. Dùng dữ liệu và video hiện có làm phần hình ảnh chính.

- **Nền và typography:** giữ Fira Sans cho chữ và Fira Code cho mã, thời gian và số đo. Dùng nền sáng trung tính cho danh sách và biểu mẫu, nền tối cho vùng replay/video. Bắt đầu với nhóm token đề xuất `#F3F5F8` nền, `#FFFFFF` panel, `#132237` chữ, `#101923` viewer và `#315EFB` hành động. Đo tương phản trên bản render. Giới hạn một màu hành động chính, thêm màu phân biệt ego và actor kèm nhãn chữ.
- **Nhịp bố cục:** dùng lưới 4/8 px, khoảng 16–24 px giữa vùng làm việc, viền mảnh và góc bo 6–8 px. Dùng ít lớp khung. Bỏ phần giới thiệu lặp, thẻ trang trí, nền gradient và ảnh hero khỏi luồng chính.
- **Dữ liệu:** hiển thị ID và thời gian bằng chữ đơn cách, số đo có đơn vị, giá trị thiếu có nhãn thích hợp. Nếu chưa có liên hệ đã xác nhận giữa thời gian log, replay esmini và video CARLA, ghi rõ từng trục thời gian và tránh đặt mốc log lên clip.

### Hàng duyệt

```text
ScenarioMiner  /  Hàng duyệt                      Pipeline thật   Người duyệt
┌ Danh sách ────────────┬ Cut-in · SCN-… ───────────────┬ Duyệt kịch bản ───────┐
│ Tìm theo mã           │ Chờ duyệt · esmini hợp lệ    │ Tham số của kịch bản  │
│ ▸ SCN-…   Cut-in      │ [2D] [esmini] [CARLA]         │ Giá trị | Khoảng     │
│   SCN-…   Phanh gấp   │ [Góc nhìn] [Chạy / Mở]        │ …                   │
│   SCN-…   Người đi bộ │                              │ Ghi chú              │
│                       │       REPLAY / VIDEO          │ [Chấp nhận]          │
│                       │ Phát ━━━●━━━━  2,14 / 5,15 s │ [Yêu cầu sửa] [Từ chối]│
│                       │ Nguồn video / mã job / ZIP   │                      │
└───────────────────────┴──────────────────────────────┴──────────────────────┘
```

- Tại khoảng 1440 px, thu gọn thanh điều hướng chung, đặt danh sách khoảng 220–248 px, panel duyệt 280–300 px và dành phần còn lại cho viewer. Dùng chiều cao ổn định cho vùng bằng chứng khi chọn, tải hoặc gặp lỗi. Chỉ cố định panel nếu vẫn xem được toàn bộ qua bàn phím và khi zoom.
- Tại khoảng 1024 px, giữ danh sách cạnh viewer nếu viewer còn đủ rộng, đưa panel duyệt xuống dưới viewer. Tại 390 px, cho phép quay lại danh sách bằng nút rõ ràng, sau đó xếp viewer, tham số và quyết định theo một cột.
- 2D phát quỹ đạo đã lưu. esmini ghi “Mở esmini”, chọn preset và giải thích cửa sổ mở trên máy người duyệt. CARLA có tên góc và ID job sau khi có kết quả, đổi góc ngay trên cùng player. Với job chỉ có chase, báo khả năng hiện có và cho chạy lại để lấy đủ ba góc. Trong lúc chuyển clip, giao diện cần thể hiện góc đang tải và góc đang nhìn nhất quán.
- Chọn một ca trong hàng thì ca đó nổi bật cả bằng màu và trạng thái có thể đọc qua công nghệ hỗ trợ. Cột bên phải hiện tham số đọc được, ghi chú và hành động theo vai trò. Từ chối và yêu cầu sửa cần ghi chú theo contract. Nếu người dùng đổi ca, ghi chú của ca trước không được gửi cho ca khác.

### Sự kiện

- Dòng đầu hiển thị Run, tập log và số sự kiện thuộc Run. Danh sách lọc theo mã hoặc loại tình huống, hiện mã sự kiện, trạng thái, mốc log và độ tin cậy nếu có. Chọn theo ID sự kiện để vẫn mở được ca chưa có scenario, sau đó hiển thị đúng trạng thái và lý do nếu API cung cấp.
- Chi tiết cho replay chiếm vùng chính. Đặt nhãn “Quỹ đạo mô phỏng”, “Quỹ đạo log” và “Ego là xe minh họa” cạnh đúng dữ liệu, khi áp dụng. Dùng khoảng cách/tốc độ đã có trong `SimReplay.tsx`; giữ màu và nhãn ego/actor nhất quán giữa hình, chú giải và số đọc.
- Nhóm nghiệp vụ gồm giá trị trích được, khoảng Min/Max đề xuất, kiểm chứng esmini và gửi duyệt. Thể hiện XML và kiểm chứng mô phỏng thành hai trạng thái. Tiêu đề nút kiểm chứng nên nói rõ nó kiểm tra kịch bản, vì thao tác này khác với nút mở viewer ở Hàng duyệt.
- Đưa phần “Ca mẫu CARLA” xuống cuối, thu gọn mặc định và giữ nhãn “Video quay sẵn” trong phần mở. Công cụ xem ca thật giữ vị trí ưu tiên.

Ba màn Nạp log, Thư viện và Báo cáo nhận shell, token, bảng và form chung trong cùng đợt. Ưu tiên xử lý bố cục chuyên sâu cho hai màn trên trước.

## 3. Thứ tự triển khai

1. **Chụp baseline và xác định trạng thái.** Đọc `AGENTS.md`, rồi các tài liệu theo đúng thứ tự repo quy định. Xem `git status --short` trước khi sửa. Dùng một Run từ fixture AV2 cùng một ca chờ duyệt để chụp Sự kiện và Hàng duyệt ở khoảng 1440 px. Ghi trạng thái dữ liệu, role và simulator trong ảnh để dùng lại khi chụp after.
2. **Dựng Hàng duyệt với dữ liệu đang có.** Dùng wireframe trên để chia `page.tsx` theo vùng danh sách, bằng chứng và quyết định. Tái sử dụng `ReviewSimulator.tsx`, `SimReplay.tsx` và API hiện tại. Bắt đầu bằng chế độ 2D có dữ liệu rồi duyệt bố cục trên browser trước khi mở rộng phần còn lại. Điều chỉnh màu và kiểu chữ trong `globals.css`, ghi token cuối vào `DESIGN.md`.
3. **Chuyển Sự kiện sang bố cục phân tích.** Di chuyển `CarlaDemo.tsx`, nhóm metadata theo Run và ca, tách state lựa chọn/bộ lọc, tách dữ liệu server khỏi bản nháp Min/Max. Chỉ thay đổi nội dung nhãn và luồng giao diện trong phạm vi yêu cầu. Nếu cần đổi hành vi nghiệp vụ hoặc contract, cập nhật rules → data model → API → AGENTS trước khi code.
4. **Áp dụng thành phần chung và hoàn thiện trạng thái.** Quy định cách trình bày loading, empty, failed, retry, mock và dữ liệu cũ. Giữ Run kiểm chứng bằng esmini, ZIP hai thư mục, hai vai trò và luồng quyết định. Giữ hợp đồng `available_views` và URL chase cũ.
5. **Kiểm chứng trên browser.** So cùng ca và cùng viewport với baseline ở 1440 px, rồi rà 1024 và 390 px. Dùng Impeccable critique/audit trên trang đã render nếu công cụ sẵn sàng. Dùng UI/UX Pro Max để rà phân cấp, độ tương phản, responsive và trạng thái thao tác. Khi detector không chạy được, vẫn chụp ảnh và walkthrough thực tế bằng browser khả dụng, rồi ghi giới hạn.

## 4. Tiêu chí bàn giao

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Hàng duyệt ở 1440 px | ID ca, trạng thái, vùng mô phỏng chính và các nút quyết định nằm trong khung làm việc ban đầu khi dùng viewport khoảng 1440×900. |
| Sự kiện ở 1440 px | Run, danh sách sự kiện và replay ca đang chọn xuất hiện trước video mẫu. Ca thiếu artifact có trạng thái giải thích được. |
| 1024 và 390 px | Thứ tự đọc giữ nguyên, trang không cuộn ngang ngoài vùng bảng có chủ đích. Điều khiển, ID dài và thông báo lỗi không chồng lấn. |
| Dữ liệu và quyền | Engineer giữ bản nháp Min/Max qua một lần refresh, reviewer chỉ quyết định đúng ca và đúng quyền. Kiểm tra ca chưa có scenario, danh sách trống và lỗi tải. |
| Simulator | 2D tua được, esmini chuyển đúng preset khi mở, CARLA mới có ba góc cùng job, đổi góc giữa lúc phát và khi tạm dừng giữ mốc. Clip cũ chỉ có chase vẫn xem được. Nếu thiếu simulator thật, ghi từng mục chưa xác nhận. |
| Khả năng sử dụng | Dùng Tab từ danh sách tới player và tới nút duyệt. Focus nhìn thấy, nút và trường có tên, trạng thái không phụ thuộc màu, lỗi có đường để thử lại. |
| Kiểm chứng kỹ thuật | Chạy production build và kiểm tra hồi quy các luồng bị sửa. Bàn giao ảnh before/after của hai màn chính, vài dòng mô tả thao tác kiểm tra và mục nào chưa chạy được. |

## Prompt cho GPT-6 Luna Max

> Đọc `AGENTS.md`, `docs/PLAN_UI_ADAS_WORKSPACE.md` và `docs/PLAN_UI_SIMULATOR_CAMERAS.md`. Triển khai thiết kế workspace ADAS theo kế hoạch này trên nhánh làm việc. Kiểm tra working tree và chụp baseline bằng một ca AV2. Làm Hàng duyệt trước với bố cục danh sách, viewer và quyết định, sau đó đưa dữ liệu của Run và replay ca thật lên trước ở Sự kiện. Tận dụng các component simulator và API đang có. Chuyển demo quay sẵn xuống mục thu gọn. Dùng UI/UX Pro Max để rà chi tiết và Impeccable để critique bản render. Kiểm tra ba viewport, thao tác bàn phím, dữ liệu cũ và các quyền hiện hành. Chạy build, bàn giao ảnh trước/sau cùng kết quả thực tế và mục chưa xác nhận.
