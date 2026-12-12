# Sổ tay tự chạy lại Benchmark Độ khớp 3 tầng (Log ↔ esmini ↔ CARLA)

Tài liệu này hướng dẫn cách **tự chạy lại toàn bộ benchmark từ đầu tới cuối bằng tay** (không cần nhờ agent), áp dụng mỗi khi nhóm cập nhật bộ dò (`detect.py`, ví dụ sửa nhận diện `pedestrian_crossing`), bộ sinh đường (`road-geometry`), hoặc cấu hình mô phỏng.

---

## Tổng quan quy trình 4 bước

1. **Bước 0:** Kéo code mới & rebuild Docker (`api`, `worker`, `carla-worker`, `web`).
2. **Bước 1:** Chạy pipeline trên web để sinh dữ liệu **Tầng B (`Log ↔ esmini`)** và xuất `manifest` của Run mới nhất.
3. **Bước 2 *(tùy chọn)*:** Bật CARLA và chạy lại các ca mới ở Hàng duyệt để có dữ liệu **Tầng C (`esmini ↔ CARLA`)**.
4. **Bước 3:** Chạy `run_fidelity_benchmark.py` để tính toàn bộ chỉ số và xuất báo cáo thô `report/benchmark_out.md`.
5. **Bước 4:** Đối chiếu & cập nhật số liệu mới vào `report/benchmark_fidelity.md`.

---

## Bước 0: Đồng bộ code mới nhất và rebuild Docker

Mở PowerShell tại thư mục gốc dự án (`d:\study\Vin\P-055`):

```powershell
# 1. Kéo code mới nhất (ví dụ từ nhánh main hoặc nhánh bạn đang làm)
git fetch origin
git pull

# 2. Rebuild đồng bộ toàn bộ container để detector & fingerprint khớp nhau
docker compose up -d --build api worker carla-worker web
```

> **Lưu ý:** Luôn build cả `api`, `worker` và `carla-worker` cùng lúc. Nếu chỉ build một container, CARLA worker sẽ báo lỗi `"Nguồn đã đổi. Hãy kiểm chứng esmini lại."` do lệch hash giữa `api` và `carla-worker`.

---

## Bước 1: Sinh dữ liệu Tầng B (`Log ↔ esmini`)

### 1.1. Chạy pipeline mới trên Web
1. Mở trình duyệt vào `http://localhost:3000`, đăng nhập (`admin` hoặc `engineer`).
2. Vào tab **Nạp log**:
   - Chọn nguồn **Argoverse 2 · Validation** (hoặc nhập thư mục con chứa tập log muốn đo).
   - Nhập **Số scenario tối đa** (ví dụ `61` hoặc `100`).
   - Bật đủ các loại tình huống cần đo.
   - **Tắt** toggle *Kiểm chứng Preflight* (để không bị loại sớm trước khi đo Tầng B; nếu muốn đo cả tỷ lệ lọc Town05 thì bật).
   - Bấm **Chạy pipeline** và đợi chạy xong `100%`.

### 1.2. Xuất danh sách `scenario_id` của riêng Run mới nhất (`manifest`)
Vì thư mục `/var/lib/scenariominer/artifacts/scenarios/` lưu kịch bản của **tất cả các Run từ trước đến nay**, bạn nên trích đúng danh sách kịch bản của **Run mới nhất** để số liệu benchmark không bị trộn với Run cũ:

```powershell
docker exec p-055-api-1 python -c "
import json
from pathlib import Path
from sqlalchemy import select
from scenariominer.db import SessionLocal
from scenariominer.models import Run, Scenario

with SessionLocal() as db:
    run = db.scalar(select(Run).order_by(Run.created_at.desc()))
    scs = db.scalars(select(Scenario).where(Scenario.run_id == run.id, Scenario.parent_scenario_id.is_(None))).all()
    data = {'run_id': str(run.id), 'name': run.name, 'scenarios': [{'scenario_id': str(s.id)} for s in scs]}
    Path('/tmp/manifest_latest.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    print(f'Run moi nhat: {run.name} ({run.id}) -> {len(scs)} kich ban goc')
"
```

---

## Bước 2 *(tùy chọn)*: Sinh dữ liệu Tầng C (`esmini ↔ CARLA`)

> Chỉ cần làm bước này khi bạn muốn đo lại **Tầng C (CARLA)** — ví dụ detector mới phát hiện thêm nhiều ca `pedestrian_crossing` mới chưa từng chạy trên CARLA. Nếu chỉ cần kiểm tra độ khớp `Log ↔ esmini` thì **bỏ qua Bước 2, nhảy thẳng sang Bước 3**.

1. **Bật máy chủ CARLA 0.9.16** trên Windows (mở PowerShell mới):
   ```powershell
   Start-Process 'D:\study\Vin\tools\CARLA_0.9.16\CarlaUE4.exe' -ArgumentList '-quality-level=Low','-RenderOffScreen','-nosound','-fps=25','-ResX=640','-ResY=360'
   ```
   Đợi khoảng 20–30 giây cho CARLA mở cổng RPC `2000`.
2. **Chạy mô phỏng CARLA cho các ca cần đo**:
   - Vào tab **Sự kiện** → gửi các kịch bản cần đo sang Hàng duyệt (nếu đang ở trạng thái Bản nháp).
   - Vào tab **Hàng duyệt** → chọn từng kịch bản (ưu tiên các ca mới như `pedestrian_crossing`) → chọn **CARLA (OpenDRIVE)** hoặc **CARLA (Town05)** → bấm **Chạy CARLA**.
   - Mỗi lần chạy thành công sẽ tự động lưu `control_log.csv` vào thư mục `review/<job_id>/` của kịch bản đó.

---

## Bước 3: Chạy script tính chỉ số Benchmark (`run_fidelity_benchmark.py`)

### 3.1. Chạy benchmark cho riêng Run mới nhất (Khuyên dùng)
```powershell
# 1. Copy script vào container api
docker cp scripts/carla_physics/run_fidelity_benchmark.py p-055-api-1:/tmp/run_fidelity_benchmark.py

# 2. Chạy benchmark trên manifest của Run mới nhất
docker exec p-055-api-1 python /tmp/run_fidelity_benchmark.py `
  --manifest /tmp/manifest_latest.json `
  --out-md /tmp/benchmark_out.md `
  --out-jsonl /tmp/benchmark_out.jsonl

# 3. Copy kết quả về máy để đọc
docker cp p-055-api-1:/tmp/benchmark_out.md report/benchmark_out.md
docker cp p-055-api-1:/tmp/benchmark_out.jsonl report/benchmark_out.jsonl
```

### 3.2. Nếu muốn chạy trên TOÀN BỘ kịch bản đang có trong Docker storage
Bỏ tham số `--manifest /tmp/manifest_latest.json`:
```powershell
docker exec p-055-api-1 python /tmp/run_fidelity_benchmark.py `
  --out-md /tmp/benchmark_out.md `
  --out-jsonl /tmp/benchmark_out.jsonl
docker cp p-055-api-1:/tmp/benchmark_out.md report/benchmark_out.md
```

### 3.3. Nếu có gán nhãn mù bằng mắt người và muốn quét lại ngưỡng V3 (`--sweep-thresholds`)
```powershell
docker cp report/labels/carla_tracking_benchmark_labels_opendrive.csv p-055-api-1:/tmp/labels.csv
docker exec p-055-api-1 python /tmp/run_fidelity_benchmark.py `
  --manifest /tmp/manifest_latest.json `
  --labels /tmp/labels.csv `
  --sweep-thresholds `
  --out-md /tmp/benchmark_out.md
docker cp p-055-api-1:/tmp/benchmark_out.md report/benchmark_out.md
```

> **Quan trọng:** Luôn xuất ra file riêng (`report/benchmark_out.md`), **KHÔNG** trỏ trực tiếp `--out-md report/benchmark_fidelity.md` để tránh ghi đè mất phần phân tích, bảng lịch sử và phần giải thích phương pháp chuyên ngành đã viết sẵn trong `report/benchmark_fidelity.md`.

---

## Bước 4: Đọc kết quả và cập nhật báo cáo chính

Mở file `report/benchmark_out.md` vừa sinh ra và đối chiếu với `report/benchmark_fidelity.md`:

1. **Mục 1 (Cấu hình):** Cập nhật commit hash (`git rev-parse --short HEAD`), phiên bản detector (ví dụ `4.4.0`), tổng số scene & số event phát hiện.
2. **Mục 2 (Tầng B — `Log ↔ esmini`):**
   - Kiểm tra `ade` (P50/P90), `rmse_lat`, `speed_rmse_actor`, `min_dist_error_abs`, `conflict_match` của **Nhóm 1 (đường thẳng)** và **Nhóm 2 (đường cong)**.
   - Kiểm tra riêng số lượng và tỷ lệ `R14a` (`passed`/`warning`) của loại tình huống vừa sửa (ví dụ `pedestrian_crossing`).
3. **Mục 2.3 (Bảng tiến trình lịch sử):** Thêm 1 dòng mới cho phiên bản detector mới để hội đồng thấy rõ tiến độ cải thiện qua từng phiên bản.
4. **Mục 3 (Tầng C — `CARLA`):** Nếu có chạy Bước 2, cập nhật số ca `R14a × V3` và `min_dist_error_carla`.

---

## Xử lý nhanh các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Báo `"Nguồn đã đổi. Hãy kiểm chứng esmini lại."` khi chạy CARLA | Container `api` và `carla-worker` đang chạy 2 bản code khác nhau | Chạy lại `docker compose up -d --build api carla-worker` |
| Web treo `"Đang chờ CARLA"` | Chưa bật `CarlaUE4.exe`, hoặc lần chạy trước bị ngắt giữa chừng khiến endpoint kẹt trạng thái `recovery` | Bật `CarlaUE4.exe`; nếu vẫn kẹt thì chạy:<br>`docker exec p-055-carla-worker-1 python -m scenariominer.carla_dispatch --confirm-server-restarted-and-runners-stopped` |
| `benchmark_out.md` có số `n` quá lớn, lẫn cả kịch bản cũ | Quên truyền `--manifest /tmp/manifest_latest.json` | Chạy lại Bước 1.2 và Bước 3.1 |
| Chạy script ngoài Docker bị lỗi `No module named scenariominer` | Chưa trỏ `PYTHONPATH` hoặc thiếu thư viện | Chạy trực tiếp trong `p-055-api-1` như Bước 3 (khuyên dùng), hoặc đặt `$env:PYTHONPATH="apps/api"` nếu đã cài đủ `requirements.txt` local |
