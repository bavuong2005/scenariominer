⚠️ Render review incomplete: browser host unavailable in this session.

# ScenarioMiner workspace — critique và kiểm tra bàn giao

## Phạm vi review

- Target: `apps/web/app/WorkspaceScreens.tsx`, `apps/web/app/page.tsx`, `apps/web/app/globals.css`.
- Thiết kế dựa trên UI/UX Pro Max Quick Reference cùng hệ thiết kế trong `DESIGN.md`: dashboard thao tác dày dữ liệu, Fira Sans/Fira Code, nhấn xanh có ngữ nghĩa, trạng thái đi kèm chữ và vùng làm việc responsive.
- Assessment A là đọc mã nguồn và contract, không phải đánh giá ảnh render.
- Assessment B không hoàn tất: Impeccable engine `0.1.31` chưa có trong cache và không được cài trong phiên review này. Browser access host unavailable nên không chụp được trang đã render.

## Assessment A — review thiết kế từ source

**Tính đặc thù:** bố cục gắn trực tiếp với nghiệp vụ ADAS: Run/dataset, mã event và scene, khoảng thời gian, replay quỹ đạo, nguồn ego, trạng thái esmini và khoảng tham số. Hàng duyệt đi theo thứ tự danh sách → bằng chứng → quyết định. Cách dùng có thể nhận ra là workspace kịch bản, không phải dashboard KPI tổng quát.

| Heuristic | Điểm / 4 | Nhận xét source |
|---|---:|---|
| Hiển thị trạng thái hệ thống | 3 | Run, nguồn thật/mock, trạng thái scenario và simulator được đặt cạnh vùng liên quan. |
| Khớp với ngôn ngữ nghiệp vụ | 3 | Dùng mã Run/event/scene, giây, m/s, ego minh họa, esmini và CARLA. |
| Kiểm soát và tự do | 3 | Danh sách và bộ lọc độc lập; ghi chú theo scenario; bản nháp Min/Max còn trong bộ nhớ qua lần polling. |
| Nhất quán | 3 | Trạng thái dùng nhãn chữ, thông số và event time có cách trình bày thống nhất. |
| Ngăn ngừa lỗi | 3 | Giá trị quan sát chỉ đọc; nút theo role; yêu cầu ghi chú trước khi sửa/từ chối. |
| Nhận biết thay vì ghi nhớ | 4 | Run, scene, event time, mã scenario và trạng thái kiểm chứng có mặt ngay cạnh replay. |
| Linh hoạt và hiệu quả | 3 | Reviewer chọn simulator/camera trong component hiện có; dữ liệu event có tìm kiếm và đổi Run. |
| Thẩm mỹ và tối giản | 3* | Ba vùng phân tách, bớt card lồng và bỏ video mẫu khỏi luồng chính. *Chưa nhìn ảnh render.* |
| Nhận diện và khôi phục lỗi | 3 | Có trạng thái tải/rỗng/lỗi; polling tự thử lại; các lỗi simulator do component cũ hiển thị. |
| Trợ giúp và tài liệu | 2 | Nhãn tham số và nút rõ; một số thuật ngữ kỹ thuật như RMSE chưa có giải thích ngay tại màn. |
| **Tổng source review** | **30 / 40** | Không phải điểm chấm trên bản render. |

### Cognitive load và persona

- **Người duyệt:** thấy bối cảnh event và trạng thái trước khi quyết định; tham số nằm cùng panel với ghi chú và nút. Ba simulator là các lựa chọn có chủ đích, camera chỉ hiện ở chế độ liên quan.
- **Kỹ sư:** Run hiện hành đứng đầu Sự kiện; replay và thao tác Min/Max/validate/submit theo cùng scenario. Polling không ghi đè khoảng Min/Max đang sửa.
- Danh sách có nhiều dòng nhưng từng lựa chọn chứa mã, loại và thời gian; người dùng có thể lọc theo mã hoặc loại. Không có modal hay chuỗi bước mới.

### Điểm tốt

1. Dữ liệu Run và replay event thật đứng trước; ca CARLA ghi sẵn nằm trong `<details>` đóng mặc định và được ghi rõ là video quay sẵn.
2. Hàng duyệt tách danh sách, viewer và panel quyết định; điều khiển simulator/review API không bị thay.
3. Tách query theo màn, chọn event và chọn scenario theo màn; comment giữ theo scenario, bản nháp Min/Max không mất khi polling.

### Vấn đề cần review tiếp

- **P1 — xác minh render còn thiếu:** chưa có ảnh desktop/tablet/mobile, nên chưa thể kết luận kích thước viewer, cắt chữ, cuộn trang hay trọng lượng thị giác đạt. Cần browser host để xem cùng dữ liệu baseline.
- **P2 — bảng tham số trên mobile:** bảng có `min-width: 490px` và cuộn ngang trong vùng bảng; kiểm tra trực tiếp tại 390 CSS px để chắc Min/Max và nhãn vẫn tìm được.
- **P2 — bản nháp chưa lưu:** Min/Max chỉ được giữ trong bộ nhớ khi polling, không tồn tại sau reload. Nhãn/nút Lưu khoảng hiện rõ, nhưng cần walkthrough người dùng thực.
- **P2 — hỗ trợ thuật ngữ:** cân nhắc tooltip/định nghĩa ngắn cho RMSE nếu reviewer nghiệp vụ chưa quen chỉ số này.

## Assessment B — detector và browser evidence

- `impeccable context`: không chạy; engine 0.1.31 cần tải/cài vào cache ngoài repo.
- `impeccable detect --json apps/web/app/page.tsx`: thử thật; launcher dừng trước scan vì cùng lỗi thiếu engine/cache.
- CUA `getState()` thấy Edge đang chạy, nhưng `createBrowserTab("iab", "http://localhost:3000")` trả `The browser access host is unavailable`. Vì vậy không có screenshot/overlay, không có browser console finding và không chấm được breakpoint render.
- API/Web kiểm tra được bằng HTTP, nhưng đây không thay thế visual review.

## Kết quả chạy thực tế

- Baseline dữ liệu sẵn có: Run `RUN-407EDA27`, `dataset=av2_val`, `scene_count=1`, `event_count=4`, `is_mock=false`; cả 4 scenario đang chờ duyệt. Không tạo thêm Run và không quyết định scenario nào.
- Reviewer GET hàng duyệt: 4 scenario. Engineer GET events của Run trên: 4 event.
- Route quyết định backend vẫn kiểm role `reviewer`; request changes/reject vẫn cần comment. Không sửa endpoint hay role.
- `docker compose --profile carla build web`: **thành công**, Next.js production compile, lint và type check đều qua.
- Web container được dựng lại riêng; API, worker, DB, CARLA worker vẫn chạy. `http://localhost:3000` trả **HTTP 200**.
- `git diff --check`: không báo whitespace error.

## Ảnh trước/sau và mục chưa xác nhận

Ảnh trước/sau chưa được tạo trong lượt này vì CUA không cung cấp browser host. Không có ảnh render nào được thay bằng mockup. Cần chụp lại đúng Run `RUN-407EDA27` ở 1440×900, 1024 px và 390 px khi browser host khả dụng.

Chưa xác nhận bằng browser: bố cục pixel thực tế, thao tác Tab/focus trên trang, tràn ngang ngoài vùng bảng, live error/retry, và hành vi reviewer/engineer sau khi đổi role trên giao diện. Chưa xác nhận CARLA/esmini runtime; phần này không đổi trong lần triển khai UI.

Questions skipped: phạm vi và thứ tự màn đã được chỉ định; ảnh render và detector cần browser host/engine khả dụng để xác nhận.
