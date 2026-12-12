# Model ML của detector

`event_filter/` là model của detector "luật nới lỏng + ML" (R1a, R25a): `meta.json` và `model_*.json` (XGBoost, JSON).
Docker Compose mount thư mục này chỉ đọc vào `/var/lib/scenariominer/models/`. Có model thì Run thật dùng nó mặc định;
không có thì Run dùng luật 4.4.0.

Thay model: chạy `ml_labeling/train/train.ipynb`, rồi chép `meta.json` và `model_*.json` từ `ml_labeling/model/` vào
`event_filter/`. Định dạng ở `docs/data_model.md`, kết quả đo ở `docs/BENCHMARK_DETECTOR.md`.
