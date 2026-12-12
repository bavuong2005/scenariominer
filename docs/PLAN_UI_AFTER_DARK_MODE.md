# Kế hoạch cải thiện UI ScenarioMiner sau dark mode

## Mục tiêu và phạm vi

Kế hoạch được lập và triển khai trên nhánh `mai-le-ba-vuong` ngày 27/11/2026. Các mục dưới đây là phạm vi đã thực hiện; trạng thái kiểm chứng và phần chưa xác nhận được ghi ở mục 7. Ưu tiên Hàng duyệt → Sự kiện → các màn còn lại. Giữ hệ màu xanh và hai theme; hoàn thiện khả năng đọc, diện tích xem bằng chứng và phản hồi thao tác.

Baseline trước khi triển khai: nhánh `mai-le-ba-vuong`; working tree có thay đổi dark mode trong `DESIGN.md`, `globals.css`, `layout.tsx`, `page.tsx` và file mới `ThemeToggle.tsx`. Đã xác nhận nhánh trước khi sửa, giữ các thay đổi này và không checkout sang main.

Tham chiếu: `AGENTS.md`, `DESIGN.md`, `docs/PLAN_UI_ADAS_WORKSPACE.md`, `docs/PLAN_UI_SIMULATOR_CAMERAS.md`. Kế hoạch này bổ sung các phần còn thiếu, không yêu cầu dựng lại workspace từ đầu.

## 1. Những điểm cần cải thiện

| Ưu tiên | Bằng chứng hiện có | Hướng cải thiện |
| --- | --- | --- |
| P0 | `globals.css` dùng nhiều chữ 9–12 px cho metadata, số đo, tham số và điều khiển; metadata queue 10 px. | Tăng cỡ chữ theo vai trò nội dung, giảm thông tin phụ luôn hiện. Chốt ở zoom 100%. |
| P0 | Hàng duyệt chia sidebar 252 px, queue 210–230 px, quyết định 260–286 px; phần còn lại chứa ba video. | Thu gọn navigation và bổ sung chế độ tập trung viewer. Giữ trình chiếu đồng thời ba góc mặc định. |
| P0 | Theme đã có nhưng CSS còn nhiều màu trực tiếp và override cuối file. | Rà cả hai theme, chuẩn hóa token và trạng thái; tránh nền sáng sót hoặc chữ tối trên nền tối. |
| P1 | Hàng duyệt chỉ có tìm kiếm; badge của queue ghi esmini ngay cả khi đang xem CARLA. | Tách rõ kiểm chứng esmini với kết quả review CARLA; thêm bộ lọc loại tình huống trên dữ liệu đã có. |
| P1 | Các thông báo lỗi/empty chủ yếu là đoạn chữ; `WorkspaceScreens.tsx` chưa có callback thử tải lại riêng. | Đưa lỗi, nguyên nhân và hành động khắc phục cạnh vùng bị ảnh hưởng. |
| P1 | Form Min/Max hiện giá trị và nút lưu, nhưng chưa truyền trạng thái dirty/pending/lỗi từng trường vào component workspace. | Làm rõ khoảng đang sửa, trạng thái lưu và lỗi hợp lệ trước khi gửi. |
| P1 | Khung tham số dùng cuộn nội bộ, queue cũng cuộn; trang còn có cuộn chính. | Giảm cuộn lồng nhau, giữ nút quyết định dễ tìm và không che nội dung khi zoom. |
| P2 | Thư viện/Báo cáo/Nạp log vẫn chủ yếu nằm trong `page.tsx`, dùng bảng/form chung. | Hoàn thiện bảng dữ liệu, trạng thái Run và empty state theo công việc từng màn. |

Các nhận định trên dựa vào source. Ảnh từ lượt dark mode trước đã xác nhận hai theme chạy trên desktop và có một lỗi nền chọn đã sửa. Chưa có audit render mới đầy đủ ở ba viewport, chưa xác nhận tất cả vấn đề bố cục đều tái hiện. Không ghi chúng là lỗi đã kiểm chứng trước khi có baseline.

## 2. Đợt A — Khả năng đọc và theme (P0)

### A1. Chốt typography và mật độ

- Chữ thao tác/nội dung chính: 14 px, line-height khoảng 1.45–1.55. Nhãn trường và tên tham số: 13 px. Metadata hỗ trợ: 12 px. Chữ 10–11 px chỉ dành cho thông tin phụ thật sự, không dùng cho số đo cần quyết định.
- Giữ Fira Sans cho nội dung; Fira Code cho ID, thời gian và số đo. Không tăng đậm đồng loạt; dùng 400/500 cho nội dung và 600/700 cho tiêu đề/lựa chọn.
- Queue: loại tình huống dễ đọc trước; mã và thời gian đứng sau. ID dài có thể copy, có nhãn đầy đủ qua focus/click; không chỉ dựa vào hover.
- Chuẩn hóa số hiển thị theo loại dữ liệu và đơn vị; giữ nguyên độ chính xác lưu trong API. Không cắt số bằng một quy tắc chung cho tất cả đại lượng.
- Nếu tăng chữ gây chật: giảm metadata phụ và lớp khung trước khi giảm lại font.

### A2. Hoàn thiện dark/light

- Rà canvas, surface, field, popup, selected, hover, focus, disabled, alert, table, scrollbar và tooltip ở cả hai theme.
- Dùng semantic token cho màu dùng chung. Giữ màu cố định có chủ đích cho video và ego/actor, kiểm tra khả năng đọc chú giải.
- Thu gom CSS override trùng khi đã có ảnh so sánh; không đổi toàn bộ CSS trong một commit lớn.
- Tôn trọng reduced motion cho chuyển động nút gạt. Kiểm tra theme đã lưu qua reload, lần mở đầu theo hệ điều hành, localStorage không khả dụng và không nháy nền sáng khi tải theme tối.

File chính: `globals.css`, `ThemeToggle.tsx`, `layout.tsx`, `DESIGN.md`.

Điều kiện đạt: nhãn điều khiển, số đo và trạng thái đọc được tại 100%; không có panel sai theme; focus rõ; chữ thường đạt tương phản 4.5:1, ranh giới điều khiển có ý nghĩa đạt 3:1. Không dùng màu làm tín hiệu duy nhất.

## 3. Đợt B — Hàng duyệt và player (P0/P1)

### B1. Dành diện tích cho bằng chứng

- Thêm nút thu gọn sidebar có tên truy cập; nhớ lựa chọn. Khi thu gọn, icon phải có tooltip khi hover và focus.
- Thêm chế độ “Tập trung mô phỏng”: tạm ẩn queue và panel quyết định, dành chiều ngang cho viewer; có nút trở lại rõ ràng. Không chạy lại simulator khi đổi bố cục.
- Giữ ba góc CARLA đồng thời ở chế độ mặc định. Dùng phóng to hiện có cho xem một góc; đổi góc giữ thời điểm và trạng thái phát.
- Chỉnh breakpoint theo độ rộng viewer thực tế. Không ép ba video quá nhỏ chỉ để giữ ba cột; màn hẹp xếp lại có chủ đích.
- Rà sticky header, vị trí tiêu đề sau chuyển màn/cuộn và khi zoom 200%; không để tiêu đề hoặc focus bị che.

### B2. Tinh chỉnh trải nghiệm xem lớn

- Bám cấu trúc player: video là lớp nền chính; tiêu đề, chuyển góc và controls là overlay gọn, có nền gradient tối để đọc được trên mọi khung hình.
- Chỉ ẩn controls khi đang phát, chuột không hoạt động và focus không ở trong controls. Tạm dừng/di chuột/focus làm hiện lại ngay.
- Chú thích phím tắt nằm trong nút “Phím tắt” hoặc panel có thể đóng; không dành hai cột cố định chiếm diện tích video. Mặc định hiện hướng dẫn ngắn lần đầu.
- Giữ Space phát/dừng, trái/phải tua 1 giây, K đổi góc. Không bắt phím khi nhập liệu, dùng selectbox hoặc có dialog khác. Không đổi K sang phát/dừng.
- Escape: thoát fullscreen về player phóng to trước; đóng player theo trạng thái tiếp theo. Khóa cuộn nền, giữ focus trong dialog và trả focus về nút mở khi đóng.
- Không thêm âm lượng/phụ đề khi artifact hiện không có âm thanh hoặc subtitle.

### B3. Trạng thái review rõ ràng

- Gắn nhãn riêng “Kiểm chứng esmini: Đạt” và “Kết quả CARLA: job …”. Phân biệt kết quả đã lưu với job đang chạy lại; nếu đang hiện kết quả trước thì ghi rõ.
- Khi job chạy: tên giai đoạn chỉ lấy từ trạng thái API có thật; không tạo phần trăm giả. Có pending và chặn gửi trùng.
- Lỗi hiển thị tại toolbar/player: mô tả ngắn, chi tiết mở rộng và thử lại theo khả năng hiện có. Thông báo môi trường phải phản ánh cấu hình server/container, không mặc định bảo reviewer mở CARLA trên máy.
- Giữ ghi chú theo scenario; gửi quyết định có pending, thành công và lỗi rõ. Không tự chọn kịch bản khác trong lúc người dùng đang ghi chú.
- Nút bị vô hiệu hóa có giải thích cạnh nhóm hành động: thiếu ghi chú, sai vai trò hoặc trạng thái không phù hợp. Backend tiếp tục kiểm quyền.

File chính: `WorkspaceScreens.tsx`, `ReviewSimulator.tsx`, `page.tsx`, `globals.css`. Tái sử dụng đồng bộ ba video và fullscreen hiện có; chưa cần thư viện player mới.

Điều kiện đạt: so ảnh cùng scenario trước/sau; viewer rộng hơn trong chế độ tập trung; phóng to/đổi góc không reset timeline; reviewer thấy trạng thái và hành động tiếp theo mà không cần đoán.

## 4. Đợt C — Sự kiện và chỉnh tham số (P1)

- Thêm filter loại tình huống và trạng thái bằng dữ liệu đã tải; hiển thị số đang lọc/tổng số, nút xóa lọc. Nếu cần lọc toàn bộ dữ liệu có phân trang, phải sửa contract backend trước.
- Run context gọn: mã, dataset, trạng thái, số scene/event và chọn Run. Giữ ca thật trước mục ca mẫu thu gọn.
- Tách rõ thời gian log và thời gian replay/video. Chỉ đặt marker event trên timeline khi phép ánh xạ đã được xác nhận; không suy ra từ duration.
- Bảng tham số: đơn vị có mặt ở ô Min/Max hoặc header nhóm; phân biệt giá trị đo với khoảng đề xuất. Có nhãn “Chưa lưu” và lỗi từng trường.
- Giữ chuỗi người dùng đang nhập cho tới khi validate; không đổi ô trống thành 0 ngay. Kiểm tra số hữu hạn và Min ≤ Max; dùng ràng buộc domain từ contract nếu có.
- Lưu thành công mới xóa dirty. Lưu lỗi giữ bản nháp. Refresh nền không ghi đè bản đang sửa; đổi scenario không gửi nhầm bản nháp.
- Tách “Lưu khoảng”, “Kiểm chứng esmini”, “Gửi duyệt” bằng mô tả điều kiện và trạng thái có thật. Không khiến người dùng hiểu Min/Max đã tạo hàng loạt kịch bản nếu pipeline chưa có chức năng đó.

File chính: `WorkspaceScreens.tsx`, `page.tsx`, `SimReplay.tsx`, `globals.css`.

## 5. Đợt D — Thành phần dùng chung và ba màn còn lại (P2)

- SelectBox: giữ kiểu hiện có, kiểm tra chọn xong đóng, chọn lại mục cũ, click ngoài, Escape/Tab, tìm bằng gõ chữ, hướng lên khi sát đáy và không bị panel cắt. Không thêm hiệu ứng làm popup nhảy vị trí.
- Toast: thành công ngắn gọn tự đóng; lỗi quan trọng còn hiển thị cạnh thao tác. Có nút đóng rõ và thông báo qua live region phù hợp.
- Loading dùng skeleton theo hình dạng vùng làm việc; giữ chiều cao viewer, tránh thay toàn trang và mất lựa chọn khi polling.
- Nạp log: tiến độ tổng và trạng thái từng bước phải nhất quán với dữ liệu backend. Kiểm tra ca Run hoàn tất mà từng dòng vẫn ghi “Chờ”; nếu API không có trạng thái từng bước thì hiển thị thông tin có thể xác nhận, không suy diễn lỗi hoặc bước hoàn tất.
- Thư viện: tìm/lọc theo dữ liệu thực có, hàng chọn rõ, tải ZIP có pending/lỗi, header bảng và đơn vị dễ đọc. Chỉ thêm sort/pagination khi có semantics và quy mô dữ liệu phù hợp.
- Báo cáo: giải thích mẫu số, phạm vi Run và dữ liệu thiếu; chưa có nhãn tay/ngưỡng thì không thêm precision/recall. Không thêm KPI trang trí.

## 6. Trình tự làm và kiểm chứng

1. Đọc repo instructions và contract theo AGENTS. Ghi working tree. Chụp baseline cùng một ca AV2 ở Sự kiện và Hàng duyệt, cả light/dark, zoom 100%; ghi viewport, role, scenario và nguồn kết quả.
2. Làm A, xem render rồi mới chốt token. Tiếp theo B1/B3, B2 và C; D làm sau. Chia commit theo phần có thể review.
3. Dùng UI/UX Pro Max để rà typography, density, contrast và controls theo Quick Reference đã được người dùng cho phép nếu Python chưa có. Dùng Impeccable critique/audit nếu công cụ hoạt động. Nếu skill/engine không chạy, ghi đúng lỗi và thực hiện review thủ công trên render; không báo đã chạy skill thành công.
4. Khi thay đổi hành vi, cập nhật `rules.md` → data model → API → AGENTS trước code; ghi rõ “không đổi schema” khi phù hợp. `DESIGN.md` cần sửa các mô tả đã cũ, ví dụ camera selection và native select, theo thiết kế cuối.
5. Kiểm tra 1440×900, 1024×768 và 390×844 CSS px ở cả hai theme; thêm zoom 200% và bàn phím. Màn hẹp không cuộn ngang toàn trang; bảng có thể cuộn trong vùng riêng có nhãn.
6. Kiểm tra loading, empty, network error, job failed, video legacy chase-only, thiếu góc, role engineer/reviewer và pending quyết định. Kiểm tra mô phỏng thật nếu hạ tầng sẵn sàng; thiếu hạ tầng phải ghi mục chưa xác nhận.
7. Chạy production build, lint/type check theo cấu hình repo và các kiểm tra hồi quy liên quan đến logic mới. Dùng kiểm tra tương tác tập trung cho SelectBox, draft tham số và đồng bộ player; không tạo hàng loạt test chỉ sao chép cấu trúc UI.
8. Bàn giao ảnh trước/sau cùng ca và viewport, file thay đổi, hành vi đã kiểm tra, kết quả lệnh và mục chưa xác nhận. Chỉ cập nhật web container khi cần xem bản mới; không restart simulator chỉ để xem CSS.

## 7. Kết quả triển khai và kiểm chứng (27/11/2026)

### Phạm vi đã triển khai

| Phần | Kết quả |
| --- | --- |
| A — Khả năng đọc và theme | Chuẩn hóa hệ token sáng/tối, font Fira đóng gói local, kích thước/chữ số, trạng thái tương tác và theme theo lựa chọn đã lưu hoặc hệ điều hành. Có nút gạt theme trong header; lựa chọn được lưu ở localStorage. |
| B — Hàng duyệt/player | Thu gọn sidebar có lưu lựa chọn; chế độ tập trung viewer; phân biệt trạng thái review với kiểm chứng esmini; CARLA player phóng to/fullscreen, đổi góc giữ timeline, hướng dẫn phím tắt dạng panel, Space/←/→/K, ẩn controls khi phát và focus/thoát bằng Escape. Lỗi CARLA hướng tới endpoint của worker. |
| C — Sự kiện/Min–Max | Lọc sự kiện theo loại/trạng thái trên dữ liệu đã tải; hiển thị số khớp/tổng; bản nháp Min/Max giữ nguyên chuỗi nhập qua polling, báo lỗi theo trường và chỉ đánh dấu đã lưu sau phản hồi thành công. |
| D — Màn và thành phần dùng chung | SelectBox đóng sau khi chọn, hỗ trợ bàn phím/typeahead, click ngoài/Escape và định vị popup tránh bị cắt; toast có live region/đóng; loading/retry theo vùng; Run progress dựa trên trạng thái API, thư viện có lọc/tải ZIP, báo cáo theo Run và không bịa precision/recall. |

Không thêm schema hay field API. Thứ tự contract trước code được giữ: `docs/rules.md` → `docs/data_model.md` → `docs/api.md` → `docs/error_flows.md` → `AGENTS.md`, sau đó mới cập nhật API/worker và web. Thay đổi worker chỉ sửa nội dung lỗi kết nối CARLA để nêu `CARLA_HOST/CARLA_PORT` và log dịch vụ.

### Baseline và quan sát render

- Ca dùng để kiểm tra: Run `RUN-54A10F04`, `av2_val`, 1 scene/4 event; Hàng duyệt chọn `SCN-FE46-002` — Phanh gấp, scene `3840ea5e`, cửa sổ 3.00–3.50 s. Trình phát 2D vẫn lấy từ dữ liệu của scenario; không sửa quyết định duyệt hay lưu tham số trong lượt kiểm tra.
- Đã rà bố cục tại 1440×900, 1024×768 và 390×844 CSS px; rà light/dark, lựa chọn vai trò/simulator, filter sự kiện, trạng thái dirty Min/Max, SelectBox, chế độ tập trung, thông báo CARLA, và zoom trình duyệt 200%. Sau khi rà, khôi phục light, zoom 100%, tài khoản kỹ sư và chế độ 2D.
- Ảnh trước/sau được xem trực tiếp trong phiên CUA nhưng chưa lưu thành file trong repo. Vì vậy không bàn giao đường dẫn ảnh; nếu cần đưa ảnh vào PR, cần chụp/lưu lại thành artifact ở một lượt có quyền ghi file ảnh từ trình duyệt.
- UI/UX Pro Max Quick Reference được dùng để chốt hướng Swiss/minimal cho workspace kỹ thuật, giữ màu xanh ScenarioMiner và Fira. Impeccable engine `0.1.31` không có trong cache phiên làm việc nên không chạy được lệnh critique/audit; phần rà render là đánh giá thủ công, không ghi nhận Impeccable đã chạy thành công.

### Kiểm chứng đã chạy

- Production build Docker cho `api`, `carla-worker`, `web` hoàn tất. Next.js production build qua compile, lint/type check và static page generation.
- Đã tạo lại riêng `api`, `carla-worker`, `web`; PostgreSQL, Redis, worker cơ sở và CARLA server không bị restart.
- `git diff --check` đạt.
- Kiểm tra tập trung thông báo lỗi worker bằng client CARLA giả lập lỗi kết nối: thông báo có `CARLA_HOST/CARLA_PORT` và không còn hướng reviewer bật CARLA 0.9.16 trên máy client.
- Trình duyệt xác nhận filter `Cut-in` thu hẹp 4 event còn 1, xóa filter trả lại 4; Min lớn hơn Max báo lỗi và khóa hành động; chọn SelectBox đóng menu; role/simulator và focus mode đổi được; thông báo lỗi CARLA mới xuất hiện sau khi cập nhật API/web.
- 200% zoom được rà trên Hàng duyệt ở cửa sổ rộng; responsive tablet/mobile được xem tại viewport riêng. Chưa lưu ảnh render.

### Còn chưa xác nhận

- Máy chủ CARLA hiện không kết nối được từ worker. Không tạo job mới và không có video CARLA mới trong lượt này; vì thế nội dung ba góc trên job thật, đồng bộ frame end-to-end và runtime GPU/RAM vẫn chưa được kiểm chứng. UI chỉ hiển thị kết quả/lỗi job đã có.
- Không walkthrough bằng phím thật trên CARLA clip mới; hành vi hotkey/focus trap đã được rà trong source, không phải end-to-end với job CARLA đang chạy.
- Chưa xác nhận trên mọi tổ hợp viewport × theme, và chưa đo tương phản pixel-by-pixel cho từng trạng thái. Lượt rà 200% chỉ thực hiện ở Hàng duyệt.
- Chưa kiểm thử trực tiếp clip legacy chase-only hoặc job thiếu góc trên browser trong lượt này; fallback tương thích được giữ trong code/API hiện có.
- Impeccable critique/audit tự động chưa chạy do thiếu runtime; đánh giá thủ công không thay thế kết quả của công cụ đó.
- Ảnh trước/sau chưa được lưu thành file. Working tree vẫn chưa commit; các thay đổi nằm trên nhánh làm việc hiện tại.
