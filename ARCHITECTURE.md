# Kiến trúc

ScenarioMiner đọc log công khai, tìm tình huống, xuất OpenSCENARIO và đưa bản đã duyệt vào thư viện.

Sơ đồ hệ thống: [docs/architecture_diagram.md](docs/architecture_diagram.md).

Hợp đồng để code, đọc theo thứ tự:

1. [docs/rules.md](docs/rules.md)
2. [docs/data_model.md](docs/data_model.md)
3. [docs/api.md](docs/api.md)
4. [docs/error_flows.md](docs/error_flows.md)

Giao diện: [docs/ADAS-24_ScenarioMiner_ Wireframe & UI flow.md](docs/ADAS-24_ScenarioMiner_%20Wireframe%20&%20UI%20flow.md). Yêu cầu sản phẩm: [docs/ADAS-24_ScenarioMiner_PRD.md](docs/ADAS-24_ScenarioMiner_PRD.md).

Code mới nằm ở `apps/api` và `apps/web` khi bắt đầu làm. Thư mục `src/` là khung khóa học, không phải pipeline ScenarioMiner.
