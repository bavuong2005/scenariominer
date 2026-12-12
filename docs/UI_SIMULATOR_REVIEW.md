# UI và simulator: critique / audit

Ngày: 26-11-2026
Phạm vi: Hàng duyệt, Sự kiện, shell dùng chung, CARLA review media và launcher esmini.

> ⚠️ Render review incomplete: browser host không có tab/browser khả dụng trong phiên này.

Đây là đánh giá từ source và CSS. Không có ảnh chụp giao diện đã render, keyboard walkthrough trong browser, detector overlay hoặc phiên CARLA/esmini đồ họa trong lượt này.

## Hệ thiết kế đã chốt

UI/UX Pro Max đề xuất Minimalism & Swiss Style, dashboard mật độ cao, chuyển động nhẹ và Fira Sans/Fira Code. Kết quả pattern mặc định thiên về landing page “Hero + Features + CTA”; không dùng cho workspace vận hành. Hệ được chốt cho ScenarioMiner:

- Lưới workspace gọn, panel trắng trên nền xám sáng; thanh điều hướng xanh navy.
- Màu hành động xanh hiện có của ScenarioMiner được giữ lại; trạng thái thành công, chú ý và lỗi có cả màu lẫn nhãn chữ.
- Fira Sans và Fira Code được đóng gói local, gồm Latin Extended để hiển thị tiếng Việt, không tải font từ Google lúc mở app.
- Bố cục Hàng duyệt là danh sách bên trái, bằng chứng và quyết định bên phải; chọn simulator, camera và chạy CARLA cùng một toolbar.
- Ba camera CARLA là ba clip của một job; đổi clip giữ `currentTime` và trạng thái phát/tạm dừng. Clip đầu tiên mở ở trạng thái tạm dừng.
- Nếu camera mới không tải hoặc giải mã được, player xóa clip cũ để tránh hiển thị nhầm góc đã chọn.
- Sự kiện ghi rõ clip CARLA là video quay sẵn. Điều hướng dùng SVG nét đơn; các hành động chính dùng nhãn tiếng Việt.

Token màu và quy tắc layout nằm ở [DESIGN.md](../DESIGN.md). Bối cảnh sản phẩm nằm ở [PRODUCT.md](../PRODUCT.md).

## Critique — Assessment A

**Độ đặc thù:** Có. Các điều khiển gắn với thao tác thật của reviewer: danh sách scenario chờ duyệt, 2D/esmini/CARLA, ba góc camera, trạng thái job và quyết định duyệt. Sự kiện tách video demo quay sẵn khỏi output của job review. Chưa thể xác nhận nhịp thị giác và bố cục cuối từ ảnh render.

**Ấn tượng tổng thể:** Luồng review có cấu trúc phù hợp sản phẩm ADAS và các trạng thái kết quả rõ hơn. Điểm dễ gây vướng còn lại là người dùng chưa biết phím cụ thể để đổi camera trong viewer esmini; hiệu năng và độ đồng bộ của ba clip cần được xác nhận trên máy CARLA thật.

**Hành trình cảm xúc:** Reviewer thấy scenario và trạng thái trước khi quyết định, sau đó chọn góc và đối chiếu thông số trong cùng màn hình. Nhãn job, số camera đã ghi và lỗi rõ ràng giúp tránh nhầm clip demo với kết quả review. Khoảng chờ tải video mới có thể làm mất cảm giác phản hồi nếu máy chủ hoặc mạng chậm; trạng thái tải hiện đã được đưa lên player.

### Điểm Nielsen

| Heuristic | Điểm / 4 | Bằng chứng source |
|---|---:|---|
| Visibility of system status | 3 | Có queued/running/succeeded/failed, thông báo tải media và `available_views`. |
| Match with the real world | 3 | Nhãn “Bám sau ego”, “Tầm nhìn tài xế”, “Từ trên xuống”; dùng video mới từ job CARLA. |
| User control and freedom | 3 | Reviewer chọn 2D/esmini/CARLA, camera, và native viewer; player giữ play/pause khi đổi clip. |
| Consistency and standards | 3 | Dùng select, button và video controls native; simulator/camera cùng một toolbar. |
| Error prevention | 3 | Enum view, khóa theo role, lỗi thiếu media có mã ổn định, clip legacy chỉ hiện chase. |
| Recognition rather than recall | 3 | Tên và mô tả camera nằm cạnh selector; job hiển thị mã ngắn và số view đã ghi. |
| Flexibility and efficiency | 3 | Có ba chế độ xem; CARLA chỉ cần chạy một job cho ba camera. |
| Aesthetic and minimalist design | 3 | Token, hierarchy và bố cục dashboard có chủ đích; chưa có ảnh render để chấm độ hoàn thiện. |
| Error recovery | 3 | Có thông báo tải lỗi, camera thiếu và job CARLA lỗi; cho phép chạy lại. |
| Help and documentation | 2 | Hướng dẫn esmini mới nói dùng native controls, chưa nêu và xác nhận phím camera cụ thể. |
| **Tổng** | **29 / 40 — Good** | Đánh giá source-only. |

### Cognitive load và persona red flags

- **Cognitive load:** Thấp đến vừa. Mỗi selector có ba lựa chọn; simulator và camera được nhóm với thao tác chạy. Các nút quyết định duyệt là một nhóm riêng bên dưới bằng chứng. Chưa walkthrough được trên viewport thật.
- **Reviewer mới:** Có thể chọn camera theo tên và biết clip đến từ job hiện tại. Có thể chưa biết phím native để đổi camera tiếp trong cửa sổ esmini.
- **Reviewer thường xuyên:** Có thể cần chờ tải trọn MP4 khi đổi camera; player giữ mốc sau khi clip mới tải xong, nhưng thời gian chờ chưa được đo.
- **Kỹ sư ADAS:** Job CARLA có `available_views`, manifest và clip riêng; cần kiểm tra thực tế ba góc bao phủ cùng đoạn sự kiện trước khi dùng như bằng chứng duyệt.

**Câu hỏi định hướng:** Hàng duyệt nên mở mặc định ở 2D để đối chiếu quỹ đạo hay giữ 2D làm mặc định nhưng đưa chase lên nổi bật hơn? Khi ba clip cùng job làm tăng dung lượng lưu trữ, ngưỡng giữ lại nên theo số ngày hay theo trạng thái duyệt?

## Audit — Assessment B

### Điểm sức khỏe

| Dimension | Điểm / 4 | Kết quả |
|---|---:|---|
| Accessibility | 3 | Label native, focus ring đặc, trạng thái/lỗi có live region; các màu chữ nhỏ đã được kiểm tra theo token. Chưa chạy keyboard/contrast trên browser render. |
| Performance | 3 | Chỉ tải góc đang xem; callback camera có giới hạn frame và clip có giới hạn thời lượng. Trình duyệt nhận MP4 dưới dạng blob nên giữ toàn clip trong memory. |
| Theming | 3 | Dùng CSS variables và bảng màu trạng thái; một số màu thành phần vẫn là literal. Workspace hiện dùng giao diện sáng duy nhất. |
| Responsive design | 3 | Có breakpoint 1050, 820 và 560 px; chưa chụp ở 1440/1024/390 px. |
| Implementation integrity | 3 | API, tương thích chase cũ, thiếu media và role có test; chưa có xác nhận CARLA thật hoặc ảnh render/detector. |
| **Tổng** | **15 / 20 — Good** | Đánh giá source-only. |

**Contrast đã đo:** `#5f6e82` trên canvas `#f3f6fa` là 4.80:1; trên nền badge `#eef1f5` là 4.59:1. Muted `#617188` trên trắng là 4.97:1. Focus blue `#315efb` trên trắng là 5.09:1. Điều này xử lý các nhãn nhỏ trước đó dùng `#8390a2` (2.99:1 trên canvas).

**Executive summary:** 15/20 (Good), hai vấn đề P2, không có P0/P1. Ứng dụng thể hiện một hệ giao diện nhất quán ở source; detector và render audit chưa chạy được, nên chưa kết luận đạt về pixel contrast, overflow hoặc thao tác thật.

**Implementation integrity verdict:** Pass ở mức source/API contract: ba artifact và manifest được publish cùng job, URL video cũ trỏ chase, quyền reviewer được giữ và thiếu media không hiện là view khả dụng. Chưa phải xác nhận CARLA runtime.

### Vấn đề theo mức độ

- **[P2] Phím camera esmini chưa được xác nhận trên viewer mục tiêu.** Vị trí: `ReviewSimulator.tsx`, `scripts/esmini_launcher.ps1`. Người dùng chọn preset lúc mở được, nhưng chưa biết phím đổi tiếp camera trong viewer. Kiểm tra `--help`/help trong đúng bản Windows ở máy demo, rồi ghi phím đã xác nhận vào hướng dẫn.
- **[P2] Ba camera CARLA chưa được kiểm thử end-to-end trên GPU thật.** Vị trí: `pipeline_core/carla_review.py`. Unit/API test xác nhận contract file và đồng bộ API, không xác nhận nội dung frame, vùng sự kiện chung, độ trễ, memory hay GPU. Chạy cut-in, phanh gấp và pedestrian trên CARLA 0.9.16; so mốc sự kiện giữa ba clip, thời gian job và RAM/GPU.

### Điểm đang hoạt động tốt

- API mặc định URL video cũ về chase; job cũ vẫn được báo `available_views: ["chase"]`.
- Manifest chỉ được công bố sau khi tạo đủ ba MP4; job lỗi dọn output mới và không thành công giả.
- Reviewer-only media endpoint, scenario/job binding và storage-root check vẫn được giữ.
- Font, icon điều hướng và ngôn ngữ chính đã theo cùng một hệ thiết kế; tôn trọng `prefers-reduced-motion` mà vẫn giữ phản hồi chữ.

### Recommended actions

1. **[P2] `/impeccable harden`** — xác nhận phím camera native trên bản esmini Windows mục tiêu, rồi cập nhật hướng dẫn.
2. **[P2] `/impeccable audit`** — chạy detector và audit browser khi engine cache và browser host sẵn sàng; chụp Hàng duyệt/Sự kiện ở desktop, tablet và mobile.
3. **[P2] `/impeccable adapt`** — đối chiếu bản render tại 1440, 1024 và 390 px; xử lý overflow/target size nếu xuất hiện.
4. **`/impeccable polish`** — bước cuối sau khi xử lý các mục trên.

## Run notes và phần chưa xác nhận

- UI/UX Pro Max CLI đã trả hệ style/typography; Impeccable skill và hai tài liệu context đã được cài/đọc. Impeccable context và `detect --json apps/web/app` không chạy được vì engine 0.1.31 chưa có trong cache và không được cài trong phiên review này. Không có overlay; báo cáo source review được lưu trong file này.
- CUA không liệt kê browser khả dụng. App/API local trả HTTP 200 khi chạy trong Compose project cô lập; stack và volumes test đã được dừng/xóa sau kiểm tra.
- Không bật CARLA 0.9.16 hoặc esmini đồ họa trong lượt kiểm tra. Phím camera esmini, ba video thật, đồng bộ mốc sự kiện và tải GPU/RAM còn phải xác nhận trên máy demo.
- `npm install` ghi nhận 3 advisory trong dependency graph hiện tại (2 high, 1 critical, Next.js 15.2.4). Không nâng phiên bản trong phạm vi UI/simulator này.

## Follow-up — UI sau dark mode (27-11-2026)

Đợt triển khai tiếp theo thêm switch theme sáng/tối, cải thiện hàng duyệt và bộ điều khiển player CARLA, filter Sự kiện/Thư viện, bản nháp Min/Max, trạng thái Run, toast/loading và SelectBox. Chi tiết thay đổi, build và giới hạn kiểm chứng nằm trong [kế hoạch triển khai sau dark mode](PLAN_UI_AFTER_DARK_MODE.md).

- Đã xem render Hàng duyệt ở desktop, tablet, mobile và 200% zoom; thao tác theme, filter, SelectBox, focus mode và trạng thái Min/Max được kiểm tra trong browser. Ảnh render chưa lưu thành artifact.
- Cửa sổ CARLA worker hiện không kết nối được máy chủ đã cấu hình, nên không tạo clip/job mới và không thể xác minh phát ba góc hay hotkey trên video runtime mới. Có thể xác nhận lại khi endpoint CARLA hoạt động.
- Impeccable engine `0.1.31` không có trong cache môi trường này. Phần critique sau dark mode là review thủ công; không có kết quả audit tự động Impeccable.
- `pytest tests/ -v`: **55 passed**. `pytest apps/api/tests/ -v`: **61 passed** trước chỉnh test role cuối; `test_review_fixes.py`: **9 passed** sau chỉnh role/thiếu media. `ruff check src/ tests/ apps/api`: **All checks passed**. Next.js production build hoàn tất.

Questions skipped: yêu cầu đã xác định phạm vi triển khai và không còn quyết định UX nào chặn phần code; câu hỏi follow-up được để ở phản hồi cuối.

## Media controls và quyền xem (27-11-2026)

- Menu tài khoản canh mép phải theo trigger; có giới hạn viewport. Play/pause và phóng to dùng SVG với tên truy cập/tooltip. Timeline và scrollbar dùng token theme.
- Engineer và reviewer đều khởi chạy/theo dõi/xem review simulation trong Hàng duyệt; chỉ reviewer ghi quyết định. Không đổi schema; requested_by vẫn lưu người khởi chạy.
- Kiểm chứng: production build web/API, ruff và 32 test API qua. Browser dark mode xác nhận menu role canh phải và engineer xem ba video CARLA đã lưu, mở fullscreen được. Không tạo job CARLA mới hoặc mở esmini native trong lượt này.

## Daylight và tối giản viewer (27-11-2026)

- CARLA export chuyển sang trời ít mây (Sun intensity 0.90, elevation 0.65 rad); camera dùng exposure histogram cố định EV 11, bù -0.1, gamma 2.2 và white balance 6500 K trên cả ba góc. Không đổi chuyển động hoặc video cũ.
- Nút đóng viewer dùng icon X có accessible label; bỏ page heading lặp ở Hàng duyệt.
- Production build web/API/carla-worker thành công; lint và 34 test API qua. CARLA Windows không trả lời ở host.docker.internal:2000 trong lần kiểm tra, nên màu/độ sáng của frame mới chưa được xác nhận trực quan. Cần mở simulator và chạy job mới; video cũ giữ nguyên.
- Tham chiếu cấu hình camera: https://carla.readthedocs.io/en/0.9.16/ref_sensors/#rgb-camera

## Town05 timeout (27-11-2026)

- Job cũ lỗi sau khoảng 42 giây; kiểm tra live sau đó thấy CARLA 0.9.16 đã ở Town05_Opt và có cả Town05/Town05_Opt trong danh sách. Khả năng load RPC timeout 35 giây trong khi map vẫn tải xong sau đó.
- Runner dùng timeout load map 60 giây và kiểm tra lại map sau lỗi RPC, không reload nếu đã đúng map; không chạy trên map khác.
- Ruff đạt, 16 test review fixes đạt (gồm timeout-map-completed, wrong-map và skip-reload). Build/recreate riêng carla-worker thành công.
- Chạy lại đúng SCN-FE46-002 qua API: job f51366ad-c905-44d0-8bb9-813704a884ab thành công, available_views gồm chase/driver/top, error null. Đây là job thật trên CARLA Windows, không phải video demo.

## Review bench và timeline (27-11-2026)

- Tên tình huống đứng trước mã scenario trong queue và tiêu đề viewer. Panel quyết định hẹp hơn trên desktop; tách vùng bằng đường kẻ nhẹ, giảm chữ đậm và canh số liệu Fira Code. Giữ nguyên quyền và lựa chọn simulator.
- MediaTimeline dùng chung 2D/CARLA: tua có tooltip giây mô phỏng khi hover/focus, tốc độ 0.5×/1×/2× và biểu tượng phát lại ở cuối. CARLA cập nhật playbackRate cho cả ba video và fullscreen; không tạo request job mới.
- Production build Next.js qua compile/lint/type check. Rà browser desktop light/dark với ca thật SCN-FE46-002 và job CARLA đã lưu cf9816fe: phát 2×, kết thúc hiện Phát lại, phát lại 0.5×, mở fullscreen và dùng K đổi sang driver giữ mốc cuối 4.28 s. Khôi phục dark mode và 1× sau kiểm tra.
- Không tạo job simulator mới; chưa đo drift frame ở từng tốc độ hoặc rà lại toàn bộ mobile/tablet trong lượt này. Ảnh được xem trực tiếp trong CUA, chưa lưu thành artifact.

## Thu gọn cột Quyết định (28-11-2026)

- Chuyển tải ZIP và nhãn bản nháp xuống dưới viewer ở cột giữa.
- Nhãn Ghi chú duyệt dùng information tooltip màu đỏ để giải thích điều kiện ghi chú và quyền; giữ mô tả cho screen reader. Quyền backend và điều kiện disable không đổi.
- Chấp nhận toàn hàng, Yêu cầu sửa/Từ chối cạnh nhau; giảm khoảng cách tham số và vùng cuộn desktop. Không ép chiều cao cố định cho toàn workspace.

## Mặc định CARLA và cân bằng góc lớn (28-11-2026)

- Hàng duyệt khởi tạo CARLA, viewer khởi tạo spotlight/chase; không tự chạy job.
- Sửa CSS focus-mode chỉ áp dụng lưới đều cho bố cục không spotlight. Spotlight dùng tỷ lệ cột 3.6:1, góc phụ xếp sát phía trên, preview giữ 16:9, không giãn chiều cao theo góc chính; bỏ giới hạn 1200px của viewer khi tập trung.
- Mobile vẫn đặt góc chính trên và hai góc phụ phía dưới. Thay đổi bố cục không remount clip hay đổi timeline.

## Gom header CARLA và tải ZIP (28-11-2026)

- Tải ZIP về footer cột Quyết định, sau các nút duyệt; footer tự đẩy xuống cuối cột khi còn chỗ.
- Gom job ID và nút bố cục vào header trong player; bỏ badge số góc. Giữ cảnh báo job legacy thiếu góc.
- Thu cụm trình chiếu desktop còn 94% chiều ngang, canh giữa; giữ tỷ lệ camera chính/phụ và giữ fullscreen nguyên kích thước.

## Gom hàng tiêu đề và toolbar (28-11-2026)

- Tên tình huống và mã/scene/thời gian nằm cạnh nhau, cùng header với trạng thái và icon tập trung; chỉ wrap khi không đủ chiều ngang.
- Nhãn simulator đặt ngang với selectbox và nút chạy, cả label góc esmini cũng dùng hàng ngang.
- ZIP nằm ngay dưới Yêu cầu sửa/Từ chối; bỏ margin auto đẩy xuống chân cột.

## Thông tin kiểm chứng và thứ tự simulator (28-11-2026)

- Chuyển XML, kết quả pipeline esmini, ego và độ dài event vào details thu gọn bên dưới viewer; đổi nhãn để phân biệt kết quả pipeline với job CARLA. Nhãn ego proxy vẫn hiện ở cột Quyết định.
- Sắp selectbox CARLA → 2D → esmini, giữ CARLA mặc định.
- Chưa bỏ esmini khỏi backend: submit/library vẫn phụ thuộc trạng thái kiểm chứng pipeline, 2D hiện dùng trajectory của esmini. Thay runner cần đổi contract và nguồn trajectory, không chỉ xóa lựa chọn UI.
