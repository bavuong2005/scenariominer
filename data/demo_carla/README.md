# Demo CARLA · ScenarioMiner

Ba ca lấy từ hồ sơ esmini đã duyệt của nhóm. Video trên tab **Sự kiện** là bản ghi camera CARLA 0.9.16. Video dùng bản đồ `Town05_Opt` và góc bám sau ego.

| Tình huống | Nguồn |
|---|---|
| Cut-in | [TC04 · SCN-7639-014](../../submission/evaluation/TC04/result.md) |
| Phanh gấp | [TC03 · SCN-7639-013](../../submission/evaluation/TC03/result.md) |
| Người đi bộ băng ngang | [TC01 · SCN-7639-001](../../submission/evaluation/TC01/result.md) |

Mỗi thư mục và gói ZIP tải từ web có ba file:

- **`town05.xosc`** dùng map có sẵn trong CARLA. Đây là bản chạy để quay video. Hai xe hoặc xe và người đi bộ được đặt lại lên phố trong Town05.
- **`standalone.xosc`** tham chiếu **`straight_road.xodr`** đi kèm. Đây là ví dụ giữ đường thẳng của nhóm để xem cách ghép OpenSCENARIO và OpenDRIVE. Bản này được kiểm tra schema.
- **`straight_road.xodr`** là bản đồ đường từ gói esmini nguồn.

Cả hai bản XML sử dụng OpenSCENARIO 1.0. Chuyển làn dùng đích tương đối và quãng đường, lệnh phanh dùng thời lượng thay cho gia tốc dạng `rate`, và đường đi bộ dùng polyline mà ScenarioRunner đọc được. Các bản Town05 phục vụ trình diễn hành vi. Vị trí trên bản đồ và chuyển động thực trong CARLA có thể khác bản esmini.

## Chạy lại một file

Mở CARLA 0.9.16 và đợi bản đồ tải xong. Dùng Python có wheel CARLA 0.9.16 và các dependency của [ScenarioRunner v0.9.16](https://github.com/carla-simulator/scenario_runner/tree/v0.9.16). Với Python 3.12 trên Windows, demo dùng NumPy 1.26.4 và OpenCV 4.10.0.84.

```powershell
$env:PYTHONPATH = 'D:\study\Vin\tools\CARLA_0.9.16\PythonAPI\carla'
python 'C:\path\to\scenario_runner\scenario_runner.py' --timeout 60 --openscenario '.\data\demo_carla\cut_in\town05.xosc'
```

Đổi sang thư mục ca khác để chạy phanh gấp hoặc người đi bộ. Để thử đường rời, dùng `standalone.xosc` và giữ `straight_road.xodr` bên cạnh.

## Tạo lại gói và video

Trong môi trường Python ở trên, cài thêm `imageio-ffmpeg`, mở CARLA rồi chạy từ thư mục repo:

```powershell
python data/demo_carla/build_demo.py --runner 'C:\path\to\scenario_runner' --carla-root 'D:\study\Vin\tools\CARLA_0.9.16'
```

Script lấy ZIP nguồn ở `submission/evaluation`, kiểm tra schema cả hai phiên bản, chạy bản Town05 qua ScenarioRunner và xác nhận hành động chính qua trạng thái actor. Video MP4 và ZIP đầu ra nằm trong `apps/web/public/carla-demo/`. Dùng `--only cut_in`, `--only hard_braking` hoặc `--only pedestrian_crossing` để tạo lại một ca.
