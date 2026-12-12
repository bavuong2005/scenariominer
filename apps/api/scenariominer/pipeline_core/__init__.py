"""Pipeline thật của ScenarioMiner: chuẩn hóa → phát hiện → tham số → .xosc → esmini.

Port từ `run_local/run01_batch.py` (bộ dò v2) và notebook `03_scenario_export.ipynb` (cell 4, 8, 10, 12).
Logic giữ nguyên để số liệu khớp mốc đã gán nhãn; chỉ bỏ biến toàn cục, biến môi trường đọc lúc import,
phần batch/multiprocessing và phần ghi file trung gian.
"""

DETECTOR_NAME = "av2-rule-detector"
DETECTOR_VERSION = "4.4.0"   # 4.4.0 (R62): người đi bộ băng qua trước xe kể cả xe dừng nhường; hở <= 20 m. 4.3.0 (R61): theo đường đi thực tế của xe
# 4.2.0 (R60): người đi bộ phải lên lòng đường, Obstacle cut-out trên hướng chạy ego
# 4.1.0: thêm oncoming_intrusion (R57), cut_out (R58); ba loại cũ như 4.0.0
                             # 4.0.0: xe bị ảnh hưởng bắt buộc, người đi bộ theo TTC, cut-in xe chen đổi làn (R54)
                             # 3.0.0: cut-in theo đường đi thực tế (R43)
GENERATOR_VERSION = "2.2.0"

EVENT_TYPES = ("cut_in", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out")
# R59: lô biến thể (R51/R52) và trợ lý LLM (R45–R47) chỉ có mô hình nhanh cho ba loại này.
BATCH_EVENT_TYPES = ("cut_in", "hard_braking", "pedestrian_crossing")
# R59: chưa có bản CARLA (bỏ preflight Town05, chặn CARLA ở Hàng duyệt, ZIP không có carla/*.xosc).
CARLA_UNSUPPORTED_TYPES = ("oncoming_intrusion",)
