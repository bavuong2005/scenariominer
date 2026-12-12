# Kế hoạch cải thiện UI và bổ sung góc nhìn mô phỏng

## 1. Kết quả cần bàn giao

Cải thiện năm màn của ScenarioMiner theo hướng ứng dụng kỹ thuật. Kỹ sư nhìn được Run đang xử lý tới đâu, sự kiện nào cần kiểm tra và lý do một kịch bản chưa gửi duyệt được. Reviewer chọn kịch bản, quan sát tình huống ở nhiều góc, xem thông số và ra quyết định trong cùng màn hình.

Trọng tâm là **Hàng duyệt**, tiếp theo là **Sự kiện**. Hoàn thiện ba màn còn lại bằng cùng một hệ thiết kế. Phạm vi camera gồm ba góc cho CARLA và ba preset tương ứng trong viewer esmini. Replay 2D tiếp tục làm chế độ đối chiếu quỹ đạo. Thay đổi camera là thay đổi cách quan sát một kịch bản.

## 2. Chuẩn bị trước khi giao cho GPT-6 Luna Max

### Nhánh và môi trường

1. Từ root repo, chạy `git status --short` và xác định các thay đổi đã có thuộc ai. Tại lúc lập kế hoạch, working tree có sửa `ReviewSimulator.tsx`, `apps/README.md`, `log.txt` và thay launcher Python bằng PowerShell. Dùng baseline đã xác nhận có launcher hoạt động. Giữ các thay đổi có chủ đích và tránh đưa log phát sinh vào PR. Tạo nhánh triển khai từ baseline đó theo quy trình nhóm.
2. Chuẩn bị Docker Desktop, CARLA Server 0.9.16 có render và esmini Windows. Mở CARLA trên máy host, sau đó chạy từ root repo:

   ```powershell
   $env:MOCK_PIPELINE = 'false'
   $env:CARLA_REVIEW_ENABLED = 'true'
   docker compose --profile carla up --build -d
   docker compose --profile carla ps
   ```

   Kiểm tra web ở `http://localhost:3000`, API ở `http://localhost:8000/health`, có `carla-worker` và worker kết nối được CARLA ở `host.docker.internal:2000` theo mặc định. Giữ dữ liệu Compose hiện có. Nếu dùng máy mới, chạy AV2 val thật, vào vai kỹ sư và gửi scenario đã kiểm chứng đạt. Fixture val mặc định có thể dùng để kiểm tra luồng; chuẩn bị thêm dữ liệu hoặc scenario thật để có đủ cut-in, phanh gấp và người đi bộ băng ngang.
3. Với mã launcher PowerShell hiện tại, chạy trong một PowerShell riêng và giữ cửa sổ mở:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\esmini_launcher.ps1 -EsminiPath 'C:\path\to\esmini\bin\esmini.exe'
   ```

   Từ tài khoản reviewer, thử 2D, nút mở viewer esmini và một job CARLA thật. Chụp ảnh baseline năm màn tại chiều rộng khoảng 1440 px, đặc biệt Hàng duyệt và Sự kiện. Ghi thời gian từ lúc bấm chạy CARLA đến khi video phát được, kích thước MP4 và cấu hình GPU. Dùng cùng một scenario cut-in để so sánh sau thay đổi.

### Cài và dùng skill

**Nên dùng cả hai theo thứ tự.** UI/UX Pro Max giúp chọn hệ thiết kế và bố cục cho một công cụ làm việc nhiều dữ liệu. Impeccable giúp ghi lại bối cảnh sản phẩm và rà các vấn đề như thứ bậc thông tin, tương phản, trạng thái lỗi và responsive. Skill thuộc IDE hoặc CLI đang chạy agent; chọn installer theo công cụ mở repo. Các lệnh dưới đây là bước chuẩn bị, chưa được chạy khi lập kế hoạch.

Tại root repo, kiểm tra `node --version`, `npm --version`, và `python --version` nếu dùng công cụ tìm kiếm Python của UI/UX Pro Max. Cài ở phạm vi project để agent mở đúng workspace có thể tìm thấy skill:

```powershell
npm install -g ui-ux-pro-max-cli
uipro init --ai antigravity --dry-run
uipro init --ai antigravity
npx impeccable install
```

- Với **Antigravity**, chọn Antigravity và phạm vi project trong installer Impeccable. Với **Codex CLI**, thay `antigravity` bằng `codex` trong hai lệnh `uipro init` và chọn Codex trong installer. Cài theo công cụ thực tế bạn dùng để mở phiên Luna. [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/README.md) · [Impeccable](https://github.com/pbakaus/impeccable#installation)
- Mở lại IDE/CLI, xác nhận agent đọc được hai skill và xem `git status --short` để biết installer đã tạo gì. Giữ hook ghi prompt `.ai-log/` theo AGENTS. Agent có thể dùng critique/audit thủ công nếu IDE không hỗ trợ design hook.
- Khởi tạo Impeccable bằng `/impeccable init` nếu IDE nhận slash command, hoặc yêu cầu agent gọi skill ở chế độ `init`. Với Codex dùng `$impeccable init`. Dùng `PRODUCT.md` và `DESIGN.md` nếu workflow tạo để ghi lại bối cảnh và quyết định thiết kế. Đưa chúng vào PR nếu nhóm muốn duy trì chúng như tài liệu dự án. [Hướng dẫn Impeccable](https://impeccable.style/docs/)
- Brief đưa cho skill: “ScenarioMiner là workspace tiếng Việt cho kỹ sư ADAS và reviewer. Ưu tiên đọc nhanh trạng thái, so sánh quỹ đạo và rà một tình huống. Bố cục desktop trước, thao tác được bằng bàn phím, màu trạng thái đi kèm chữ, số liệu luôn có đơn vị. Giữ tiếng Việt nhất quán.” Dùng UI/UX Pro Max để đề xuất một bộ token và bố cục. Dùng Impeccable để critique bố cục đó và audit lại giao diện sau khi có ảnh thật. Chốt một bộ token duy nhất cho toàn app.

## 3. Góc nhìn đề xuất

| Góc | Reviewer dùng để | CARLA | esmini |
|---|---|---|---|
| **Bám sau ego** (mặc định) | Theo dõi ego và actor trong bối cảnh thành phố | Giữ preset hiện có, khoảng 9 m sau ego, cao 4,5 m, nghiêng xuống 17° | `fixed`, bám sau xe |
| **Tầm nhìn tài xế** | Xem khi nào xe chen làn, xe phanh hoặc người đi bộ xuất hiện phía trước | Camera RGB hướng trước, đặt ở tầm kính trước mui hoặc tầm mắt tùy model. Kiểm tra clip vào nội thất và chốt vị trí trên model ego thật | `driver` |
| **Từ trên xuống** | Quan sát diễn biến theo làn, vị trí tương đối, đường băng ngang | Gắn vào ego, bắt đầu thử cao 20–30 m, pitch −90°. Chỉnh độ cao/FOV để thấy cả vùng sự kiện | `top` |

CARLA dùng cùng một lần chạy để ghi ba video. Reviewer đổi góc ở cùng thời điểm phát, không cần gửi job khác. Các thông số vị trí mới ở trên là giá trị khởi đầu để chỉnh trên cả ba loại ca. Với esmini, chọn góc ban đầu trên web và đổi tiếp ngay trong viewer bằng phím `k` sau khi xác nhận trên bản cài. [CARLA Python API 0.9.16](https://carla.readthedocs.io/en/0.9.16/python_api/) · [esmini Command Reference](https://esmini.github.io/command-reference.html)

Góc thứ tư **ngang bên đường** để sau nếu ba góc trên còn bỏ sót đoạn cần quan sát. Góc cố định bên đường cần chọn điểm đặt theo vùng sự kiện vì actor có thể đi khỏi khung.

## 4. Thứ tự triển khai

### A. Chốt contract và giao diện mục tiêu

Đọc theo thứ tự trong AGENTS: rules → data model → API → error flows → wireframe → architecture → PRD. So sánh với `apps/web/app/page.tsx`, `globals.css`, `ReviewSimulator.tsx`, `SimReplay.tsx` và `CarlaDemo.tsx`. Khi cập nhật hành vi camera, sửa `docs/rules.md` (R19a), `docs/data_model.md`, `docs/api.md`, `AGENTS.md` theo thứ tự trước khi code. Cập nhật các mô tả liên quan trong error flows/wireframe và hướng dẫn chạy.

Chốt bố cục Hàng duyệt với danh sách bên trái, vùng mô phỏng rộng bên phải. Trên vùng mô phỏng có tên ca và trạng thái, tiếp theo là bộ chọn **2D · esmini · CARLA**. Chỉ hiện bộ chọn camera khi có ý nghĩa với chế độ đó. Thông số và ghi chú duyệt ở dưới hoặc trong panel thứ cấp. Nút duyệt, yêu cầu sửa và từ chối nhìn phân biệt được. Khi thu hẹp màn hình, xếp danh sách và chi tiết theo cột, tránh thu nhỏ video đến mức khó thấy actor.

### B. Làm lớp UI chung

1. Đặt token trong `apps/web/app/globals.css` cho nền, panel, viền, chữ, trạng thái, spacing và focus. Tái dùng stack Next.js/React/CSS hiện có. Tách từng phần lớn khỏi `page.tsx` nếu cần để giữ code dễ đọc; giữ luồng gọi API, quyền và trạng thái qua các màn.
2. **Nạp log:** làm rõ nguồn, loại tình huống, nút chạy, tiến độ, số scene đọc và lỗi theo Run. **Sự kiện:** phân cấp danh sách, bộ tìm kiếm, chi tiết, replay, kiểm chứng, tải ZIP và gửi duyệt. Đặt nhãn **Video demo quay sẵn** cho phần mẫu. Đặt nhãn **Khoảng tham số đề xuất** và giải thích ngắn rằng Min/Max dùng để lưu khoảng; kiểm chứng esmini chạy lại kịch bản đã sinh.
3. **Hàng duyệt:** giữ scenario đang chọn khi tải lại dữ liệu nếu nó vẫn nằm trong hàng. Thể hiện rõ chưa chạy, đang chờ, đang chạy, thành công, lỗi và thử lại. Giữ nhãn ego minh họa và nguồn Town05 ở nơi xem. **Thư viện:** làm rõ bộ lọc, trạng thái và tải bản làm việc/bản đã duyệt. **Báo cáo:** ưu tiên Run đang chọn, số liệu có đơn vị và trạng thái thiếu dữ liệu, theo đúng điều kiện hiển thị precision/recall hiện có.
4. Dùng nút/form native hoặc component đã hỗ trợ keyboard. Gắn label cho input, focus nhìn thấy được, trạng thái có chữ, lỗi hiện sát hành động liên quan, và dùng live region cho tiến độ cần thông báo. Rà ở khoảng 1440, 1024 và 390 px, kể cả bảng dài và ghi chú lỗi dài.

### C. CARLA ghi nhiều góc và công bố kết quả

1. Sửa `apps/api/scenariominer/pipeline_core/carla_review.py`. Chuẩn hóa ba preset `chase`, `driver`, `top` trong một cấu hình. Tạo ba RGB sensor bám ego sau khi xác định đúng actors của job. Tái dùng thiết lập camera hiện tại, gồm tắt motion blur, flare và bloom. Giữ một tiến trình ScenarioRunner cho cả ba góc; kiểm tra đoạn đầu để không bỏ mất hành động do sensor gắn muộn.
2. Thu frame theo `frame` và timestamp mô phỏng của CARLA. Sau capture, tìm đoạn phủ chung và resample cả ba trên cùng một mốc bắt đầu và lưới thời gian, thay vì lấy frame đầu từng camera làm 0. Đặt 960×540, 25 fps làm baseline; đo tải GPU, CPU, RAM, thời gian job và kích thước so với bản cũ. Giới hạn bộ đệm theo số frame/thời lượng hoặc ghi JPEG tạm ra đĩa, tránh để callback chặn nhau khi encode. Nếu máy yếu, thử độ phân giải/FPS thấp hơn đồng nhất cho cả ba rồi đo lại.
3. Khi lỗi giữa chừng, giải phóng cả sensor đã tạo và subprocess theo cơ chế cleanup hiện có. Kiểm tra đủ dữ liệu ở cả ba góc, đồng thời vùng hành động quan trọng nằm trong đoạn phủ chung. Nếu thiếu góc hoặc đoạn hành động, báo job lỗi có thể chạy lại. Ghi các MP4 tạm trước, công bố manifest và đánh dấu `succeeded` sau khi cả ba file có thể phát. Giữ job cũ theo thư mục riêng.
4. Sửa `review_simulations.py`, `main.py` và điều chỉnh `worker.py` nếu cần cho trạng thái. Đề xuất giữ `POST /scenarios/{scenario_id}/review-simulations` hiện tại. Thêm `available_views` cho API job và dùng `GET .../{job_id}/video?view=driver` hoặc `?view=top`; URL cũ mặc định trả chase. Lưu `video.mp4` cho chase, hai MP4 riêng và manifest theo job trên volume hiện tại. Job cũ có `video.mp4` nhận một góc chase, có thể chạy lại để lấy đủ góc. Dùng enum camera và ánh xạ file cố định, kiểm tra role reviewer, scenario/job, trạng thái và storage root như route hiện tại. Cách này có thể dùng contract JSON và artifact hiện có, không cần migration DB.
5. Trong `ReviewSimulator.tsx`, dùng một video player. Khi đổi góc, giữ mốc phát và play/pause, đợi metadata của nguồn mới rồi seek và tiếp tục theo trạng thái trước đó; clamp thời điểm về duration nếu cần. Chỉ tải góc đang xem, hủy fetch cũ và thu hồi object URL khi đổi nguồn. Xử lý đổi góc nhanh, đổi scenario khi job đang chạy và lỗi tải video. Hiện thời điểm hoặc ID lần chạy để phân biệt kết quả cũ với lần đang chờ. Giữ lựa chọn 2D/esmini độc lập với camera CARLA.

### D. esmini chọn góc khi mở viewer

Trong `ReviewSimulator.tsx`, thêm selector góc mở viewer. Truyền một giá trị enum tới `scripts/esmini_launcher.ps1`, ví dụ qua query `/launch?camera=driver` trên POST ZIP hiện tại. Launcher ánh xạ `chase → fixed`, `driver → driver`, `top → top`; mặc định chase với request cũ và từ chối giá trị ngoài danh sách. Truyền giá trị đã ánh xạ vào `--camera_mode`. Giữ CORS/loopback, cách lấy ZIP, giới hạn chạy một viewer và mở ở trạng thái tạm dừng. Cho biết thao tác Space để chạy nếu viewer mở tạm dừng và phím đổi góc trong cửa sổ esmini. Kiểm tra `--help` hoặc `h` trên máy demo trước khi chốt nhãn hướng dẫn.

## 5. Kiểm chứng và tiêu chí hoàn thành

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Luồng dữ liệu mới | Run AV2 thật → event → sinh và kiểm chứng esmini → gửi duyệt → reviewer chạy CARLA, mở esmini hoặc xem 2D → quyết định duyệt và tải ZIP theo quyền |
| Ba loại tình huống | Cut-in thấy thời điểm đổi làn; phanh gấp thấy hai xe và khoảng cách; người đi bộ thấy đoạn băng qua. Kiểm tra phần hành động trong cả ba video, nhất là tầm nhìn tài xế và khung nhìn từ trên |
| Đồng bộ CARLA | Ba góc cùng job, cùng trục thời gian. Đổi góc giữa lúc phát, khi pause và sau khi tua. Kiểm tra cùng một mốc sự kiện, mục tiêu sai lệch không quá 0,1 s trong đoạn phủ chung |
| Tương thích | Job CARLA cũ phát được chase. ZIP vẫn có `esmini/` và `carla/`. Demo ở Sự kiện có nhãn quay sẵn, kết quả Hàng duyệt gắn với job của ca đã chọn |
| Hồi phục và quyền | CARLA tắt, worker vắng, góc không hợp lệ, launcher tắt, đổi góc nhanh, mở lại trang và retry sau lỗi. Reviewer/engineer giữ nguyên quyền. Kiểm tra cả truy cập đường video bằng job thuộc scenario khác |
| Hiệu năng | Ghi lại cold/warm run, số frame mỗi góc, thời lượng encode, dung lượng tổng, GPU/RAM và so với baseline. Chốt ngưỡng chấp nhận trên máy demo. Nếu vượt, tối ưu thông số hoặc tài nguyên trước khi merge |
| UI | Chụp trước/sau Hàng duyệt và Sự kiện; rà cả năm màn bằng bàn phím, desktop và chiều rộng nhỏ. Chạy Impeccable critique/audit và sửa lỗi ảnh hưởng thao tác |

Chạy lint và test repo theo CI khi triển khai. Dùng `ruff check src/ tests/ apps/api`, `pytest tests/ -v`, `pytest apps/api/tests -v` trong môi trường thích hợp, và build web bằng Docker hoặc `npm run build` tại `apps/web`. Bổ sung kiểm tra hồi quy cho hợp đồng video cũ/mới, camera không hợp lệ và job thiếu media. Kiểm tra CARLA GPU và viewer esmini thủ công trên máy demo; ghi phần nào chưa được xác nhận nếu thiếu môi trường.

## 6. Prompt bàn giao cho agent

> Đọc `AGENTS.md` và `docs/PLAN_UI_SIMULATOR_CAMERAS.md`, rồi triển khai kế hoạch trên nhánh làm việc. Kiểm tra working tree và baseline trước. Dùng UI/UX Pro Max để chốt một hệ thiết kế cho workspace tiếng Việt, dùng Impeccable để critique và audit. Ưu tiên Hàng duyệt và Sự kiện. CARLA ghi chase, driver và top trong cùng một job, đổi góc giữ thời điểm phát. esmini chọn preset khi mở viewer và vẫn dùng điều khiển native. Giữ tương thích video cũ, vai trò, artifact và luồng Run theo kế hoạch. Cập nhật contract trước code theo AGENTS, chạy kiểm chứng, và ghi rõ kết quả thực tế cùng những điểm chưa xác nhận.
