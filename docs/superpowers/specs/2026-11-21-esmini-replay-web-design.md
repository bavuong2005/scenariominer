# Phát lại mô phỏng esmini trên web — thiết kế ngắn

Ngày: 2026-11-21 · Nhánh: `feat/pipeline-tags-val-data` (PR #9, người dùng chọn). Trạng thái: **đã duyệt**.

## Mục đích

Phục vụ **demo**: người xem mở một kịch bản trên web và thấy esmini chạy kịch bản đó (nhìn từ trên xuống, 2D),
rồi tải được kịch bản về chạy lại trên esmini. Thay ô "TOP VIEW · TRAJECTORY" hiện là SVG cố định, giống nhau
mọi kịch bản (không phải dữ liệu thật).

**Quy trình demo**: chạy pipeline → esmini chạy thử từng kịch bản → mở kịch bản, xem mô phỏng để kiểm tra →
rồi mới duyệt. Tải kịch bản được **bất cứ lúc nào**, không phải chờ duyệt.

**Thành công** = chạy pipeline (hoặc bấm *Chạy thử trong esmini*) → mở kịch bản → bấm Play thấy ego/actor
chuyển động đúng như esmini tính; tải `.zip` về, giải nén, `esmini --osc` chạy được ngay.

## Phạm vi

- Mục tiêu: hiển thị đúng quỹ đạo esmini đã tính; Play/Pause, kéo thời gian; tải kịch bản chạy được.
- Không làm: bản đồ AV2 thật / chế độ "Log thực tế" (để sau); hình 3D/video; chạy bù quỹ đạo cho kịch bản cũ;
  chuyển AV2 → OpenDRIVE.
- Không được: web tự nội suy chuyển động từ tham số (không phải kết quả esmini); để bản tải trước khi duyệt
  bị nhầm là bộ kiểm thử chính thức (thư viện R20 giữ nguyên: chỉ `approved` + esmini đạt).

## Cách làm đã chọn (A)

| Cách | Đánh đổi | Chọn |
|---|---|---|
| **A. Lưu quỹ đạo khi esmini chạy, web phát lại** | Đơn giản; kịch bản tạo trước thay đổi chưa có quỹ đạo tới khi chạy lại | **Có** (người dùng chọn) |
| B. Như A + thiếu thì chạy esmini lúc mở xem rồi lưu | Xem được cả kịch bản cũ; thêm việc chạy esmini trong request GET | Không |
| C. Web tự tính chuyển động từ tham số | Không phải kết quả esmini | Loại |

## Thiết kế

**Backend**
- `run_esmini` đã có bảng `dat2csv` (`time, name, x, y, h, speed`, bước 0,05 s). Đổi thành dữ liệu quỹ đạo gọn
  (`SimulationOutcome.trajectory`): `{dt, duration, entities: {Ego: {t,x,y,h,speed}, Actor: {...}}, actor_kind: car|pedestrian}`,
  số làm tròn 3 chữ số.
- Lưu `trajectory.json` cạnh `scenario.xosc` ở **cả hai chỗ esmini chạy**: worker (pipeline) và
  `POST .../simulate` (*Chạy thử*). Chạy thử thất bại thì xóa `trajectory.json` cũ để không hiện quỹ đạo lỗi thời.
- API mới `GET /api/v1/scenarios/{id}/trajectory` (mọi vai trò đã đăng nhập): trả quỹ đạo + đường mẫu
  (`lane_width` 3,5 m, 2 làn/chiều) + quỹ đạo log để chồng (`log_t`, `log_rel` từ `logical.json`) +
  `ego_is_proxy`. Không có file → 404 `NO_TRAJECTORY` "Bấm Chạy thử trong esmini để xem mô phỏng." Run mock → 404 `MOCK_RUN`.
- Tải bản làm việc (mới): `GET /api/v1/scenarios/{id}/download` (mọi vai trò đã đăng nhập), tải **mọi trạng thái**
  miễn Run thật và có `.xosc`. Trả `.zip` gồm `{code}.xosc` + `straight_road.xodr` (đúng tên `.xosc` tham chiếu);
  tên zip ghi trạng thái: `{code}_ban-nhap.zip` / `_cho-duyet` / `_da-duyet`, thêm `_esmini-chua-dat` nếu `sim_status ≠ passed`.
  Run mock → 404 `MOCK_RUN`; thiếu `.xosc` → 404 `ARTIFACT_NOT_FOUND`.
- Thư viện: `GET /api/v1/library/{id}/download` giữ điều kiện cũ (approved + passed), thêm `file=zip` cùng định dạng
  gói trên để bản chính thức cũng giải nén chạy được ngay. Cập nhật R20/`docs/api.md`: phân biệt bản làm việc và bộ chính thức.

**Web**
- Component riêng `apps/web/app/SimReplay.tsx` (SVG, không thêm thư viện), dùng ở trang Sự kiện và Hàng duyệt.
- Phong cách theo hình minh họa AV2 Motion Forecasting người dùng gửi: mặt đường xám, vạch làn trắng mảnh, xe là hộp
  bo góc có màu (ego xanh lá như AV trong hình, actor cam), người đi bộ là biểu tượng tím.
- **Vệt lịch sử** (người dùng yêu cầu): mỗi đối tượng kéo theo đường đã đi trong ~3 s gần nhất tính tới thời điểm đang
  xem, cùng màu đối tượng, mờ dần về phía cũ (giống vệt đuôi trong hình AV2). Kéo thanh thời gian lùi thì vệt co theo.
  Đường vẫn là **đường thẳng mẫu** esmini chạy (không vẽ bản đồ AV2).
- Vẽ: 4 làn, hộp xe 4,5 × 1,8 m / người 0,6 m; khung nhìn bám ego (~80 m).
  Nhãn "xe minh họa" khi `ego_is_proxy`. Nhãn "đường thẳng mẫu" luôn hiện; thêm cảnh báo khi có tag `duong_cong`.
- Điều khiển: Play/Pause, thanh thời gian, đọc số `t`, tốc độ ego/actor, khoảng cách; bật/tắt chồng quỹ đạo log
  (vị trí actor theo log = vị trí ego mô phỏng + `log_rel` tại cùng thời điểm).
- Không có quỹ đạo → khung trống + hướng dẫn bấm *Chạy thử*. Nút **Tải kịch bản (.zip)** luôn hiện cạnh hình với Run
  thật, kèm chữ nhỏ "bản nháp — chưa duyệt" khi chưa duyệt.

**Docs/test**: cập nhật `docs/api.md`, `docs/data_model.md` (artifact `trajectory.json`), `docs/rules.md` (R12: chạy thử
cập nhật cả quỹ đạo). Test API: worker lưu quỹ đạo, chạy thử ghi/xóa quỹ đạo, endpoint 200/404, zip đúng 2 file và
`.xosc` trỏ đúng tên `.xodr`. Web: `npm run build` sạch (repo chưa có test web).

## Quyết định của người viết (bạn kiểm lại)

- Người dùng quyết: tải được bất cứ lúc nào. Người viết chọn cách thực hiện: route riêng cho bản làm việc, tên file ghi
  trạng thái; thư viện (bộ chính thức) giữ nguyên điều kiện.
- Định dạng `trajectory.json` gọn thay vì lưu CSV thô; SVG thay vì canvas/thư viện vẽ.
- Gói `.zip` thay vì đổi tên file `.xodr` khi tải lẻ.
- Ảnh AV2 người dùng gửi được hiểu là mẫu phong cách hiển thị, không phải yêu cầu vẽ bản đồ thật.
